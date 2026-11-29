import React, { useState, useEffect } from 'react';
import {
  Sprout,
  TreePine,
  CheckCircle2,
  AlertTriangle,
  Info,
  Sparkles,
  Upload,
  TestTube,
  Image as ImageIcon,
  Layers,
  ShieldAlert,
  ClipboardList,
  Trash2,
  Clock,
  HelpCircle,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useLanguage } from '../context/LanguageContext';
import api from '../api/axios';

function CropAdvisory() {
  const { t } = useLanguage();

  const [farms, setFarms] = useState([]);
  const [selectedFarmId, setSelectedFarmId] = useState('');
  const [farmImages, setFarmImages] = useState([]);
  const [farmTests, setFarmTests] = useState([]);
  const [savedAdvisories, setSavedAdvisories] = useState([]);

  const [selectedImageId, setSelectedImageId] = useState('');
  const [selectedTestId, setSelectedTestId] = useState('');
  const [useNewTest, setUseNewTest] = useState(false);
  const [newTest, setNewTest] = useState({
    nitrogen: '',
    phosphorus: '',
    potassium: '',
    ph: '',
    organic_matter: '',
    moisture: '',
  });

  const [uploadingImage, setUploadingImage] = useState(false);
  const [season, setSeason] = useState('');
  const [irrigation, setIrrigation] = useState('');
  const [generating, setGenerating] = useState(false);
  const [activeReport, setActiveReport] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    async function loadInitial() {
      try {
        const [farmsRes, advRes] = await Promise.allSettled([
          api.get('/api/farms'),
          api.get('/api/advisory'),
        ]);
        if (!mounted) return;
        if (farmsRes.status === 'fulfilled' && Array.isArray(farmsRes.value.data)) {
          const flist = farmsRes.value.data;
          setFarms(flist);
          if (flist.length > 0) {
            setSelectedFarmId(String(flist[0].id));
          }
        }
        if (advRes.status === 'fulfilled' && Array.isArray(advRes.value.data)) {
          setSavedAdvisories(advRes.value.data);
          if (advRes.value.data.length > 0) {
            setActiveReport(advRes.value.data[0]);
          }
        }
      } catch (err) {
        console.error('Failed to load advisory initial data', err);
      } finally {
        if (mounted) setLoading(false);
      }
    }
    loadInitial();
    return () => {
      mounted = false;
    };
  }, []);

  // Whenever selectedFarmId changes, fetch images and soil tests strictly for THAT farm
  useEffect(() => {
    if (!selectedFarmId) {
      setFarmImages([]);
      setFarmTests([]);
      setSelectedImageId('');
      setSelectedTestId('');
      return;
    }
    let mounted = true;
    async function loadFarmResources() {
      try {
        const [imgRes, testRes] = await Promise.allSettled([
          api.get(`/api/farms/${selectedFarmId}/images`),
          api.get(`/api/farms/${selectedFarmId}/soil-tests`),
        ]);
        if (!mounted) return;
        const imgs = imgRes.status === 'fulfilled' && Array.isArray(imgRes.value.data) ? imgRes.value.data : [];
        const tests = testRes.status === 'fulfilled' && Array.isArray(testRes.value.data) ? testRes.value.data : [];
        setFarmImages(imgs);
        setFarmTests(tests);
        setSelectedImageId(imgs.length > 0 ? String(imgs[0].id) : '');
        setSelectedTestId(tests.length > 0 ? String(tests[0].id) : '');
        setUseNewTest(tests.length === 0);
      } catch (err) {
        console.error('Error loading farm resources', err);
      }
    }
    loadFarmResources();
    return () => {
      mounted = false;
    };
  }, [selectedFarmId]);

  const handleUploadNewImage = async (e) => {
    const file = e.target.files?.[0];
    if (!file || !selectedFarmId) return;
    setUploadingImage(true);
    try {
      const formData = new FormData();
      formData.append('farm_id', selectedFarmId);
      formData.append('file', file);
      const res = await api.post('/api/images/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const uploaded = res.data;
      setFarmImages((prev) => [uploaded, ...prev]);
      setSelectedImageId(String(uploaded.id));
      toast.success(t('upload_success'));
    } catch (err) {
      toast.error(err.response?.data?.detail || t('upload_error'));
    } finally {
      setUploadingImage(false);
      e.target.value = '';
    }
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!selectedFarmId) {
      toast.error(t('select_farm_required'));
      return;
    }

    const hasImage = Boolean(selectedImageId);
    const hasExistingTest = !useNewTest && Boolean(selectedTestId);
    const hasInlineTest =
      useNewTest &&
      newTest.nitrogen !== '' &&
      newTest.phosphorus !== '' &&
      newTest.potassium !== '' &&
      newTest.ph !== '';

    if (!hasImage && !hasExistingTest && !hasInlineTest) {
      toast.error(t('advisory_input_required'));
      return;
    }

    const payload = {
      farm_id: Number(selectedFarmId),
      soil_image_id: hasImage ? Number(selectedImageId) : null,
      soil_test_id: hasExistingTest ? Number(selectedTestId) : null,
      inline_soil_test: hasInlineTest
        ? {
            nitrogen: Number(newTest.nitrogen),
            phosphorus: Number(newTest.phosphorus),
            potassium: Number(newTest.potassium),
            ph: Number(newTest.ph),
            organic_matter: newTest.organic_matter !== '' ? Number(newTest.organic_matter) : null,
            moisture: newTest.moisture !== '' ? Number(newTest.moisture) : null,
          }
        : null,
      save_inline_soil_test: true,
      season: season || null,
      irrigation_available: irrigation || null,
    };

    setGenerating(true);
    try {
      const res = await api.post('/api/advisory/generate', payload);
      const created = res.data;
      setActiveReport(created);
      setSavedAdvisories((prev) => [created, ...prev]);
      if (hasInlineTest && created.soil_test_id) {
        const testRes = await api.get(`/api/farms/${selectedFarmId}/soil-tests`);
        if (Array.isArray(testRes.data)) {
          setFarmTests(testRes.data);
          setSelectedTestId(String(created.soil_test_id));
          setUseNewTest(false);
        }
      }
      toast.success(t('advisory_success'));
    } catch (err) {
      toast.error(err.response?.data?.detail || t('advisory_error'));
    } finally {
      setGenerating(false);
    }
  };

  const handleDeleteAdvisory = async (id, e) => {
    e.stopPropagation();
    try {
      await api.delete(`/api/advisory/${id}`);
      setSavedAdvisories((prev) => prev.filter((a) => a.id !== id));
      if (activeReport?.id === id) {
        setActiveReport(null);
      }
      toast.success('Advisory report deleted');
    } catch {
      toast.error('Failed to delete advisory report');
    }
  };

  const getStatusClass = (status) => {
    if (status === 'Healthy') return 'status-healthy';
    if (status === 'Moderate') return 'status-attention';
    if (status === 'Needs Attention') return 'status-attention';
    return 'status-poor';
  };

  const getSuitabilityBadgeStyle = (tier) => {
    if (tier === 'High') return { background: '#dcfce7', color: '#166534' };
    if (tier === 'Moderate') return { background: '#fef3c7', color: '#92400e' };
    return { background: '#fee2e2', color: '#991b1b' };
  };

  if (loading) {
    return (
      <div className="page-container">
        <div className="loading-center">
          <div className="spinner"></div>
          <p>{t('loading')}</p>
        </div>
      </div>
    );
  }

  const rpt = activeReport?.report_data;

  return (
    <div className="page-container">
      <div className="page-header">
        <div className="page-title-group">
          <Sprout size={26} className="title-icon" />
          <div>
            <h1>{t('ai_advisory_title')}</h1>
            <p className="subtitle">{t('ai_advisory_subtitle')}</p>
          </div>
        </div>
      </div>

      {/* Input Builder Card */}
      <div className="card" style={{ marginBottom: 24 }}>
        <form onSubmit={handleGenerate}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 16 }}>
            {/* 1. Farm Selector */}
            <div className="form-group">
              <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 600 }}>
                <TreePine size={16} /> {t('select_farm')} *
              </label>
              <select
                className="form-control"
                value={selectedFarmId}
                onChange={(e) => setSelectedFarmId(e.target.value)}
                required
              >
                <option value="">-- {t('select_farm')} --</option>
                {farms.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.farm_name} {f.field_name ? `(${f.field_name})` : ''} {f.location ? `- ${f.location}` : ''}
                  </option>
                ))}
              </select>
            </div>

            {/* 2. Season */}
            <div className="form-group">
              <label style={{ fontWeight: 600 }}>{t('season_label')}</label>
              <select className="form-control" value={season} onChange={(e) => setSeason(e.target.value)}>
                <option value="">{t('not_specified')}</option>
                <option value="Kharif">{t('season_kharif')}</option>
                <option value="Rabi">{t('season_rabi')}</option>
                <option value="Summer">{t('season_summer')}</option>
              </select>
            </div>

            {/* 3. Irrigation */}
            <div className="form-group">
              <label style={{ fontWeight: 600 }}>{t('irrigation_label')}</label>
              <select className="form-control" value={irrigation} onChange={(e) => setIrrigation(e.target.value)}>
                <option value="">{t('not_specified')}</option>
                <option value="Yes">{t('irrigation_yes')}</option>
                <option value="Limited">{t('irrigation_limited')}</option>
                <option value="No">{t('irrigation_no')}</option>
              </select>
            </div>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: 20, marginTop: 12 }}>
            {/* Image Selection / Upload */}
            <div style={{ padding: 14, borderRadius: 10, border: '1px solid #e2e8f0', background: '#f8fafc' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 600, marginBottom: 8 }}>
                <ImageIcon size={16} /> {t('select_existing_image')}
              </label>
              <select
                className="form-control"
                value={selectedImageId}
                onChange={(e) => setSelectedImageId(e.target.value)}
                disabled={!selectedFarmId}
              >
                <option value="">-- None / Skip Image --</option>
                {farmImages.map((img) => (
                  <option key={img.id} value={img.id}>
                    #{img.id} {img.original_filename}
                    {img.latest_analysis ? ` (${img.latest_analysis.predicted_soil_name} - ${img.latest_analysis.confidence}%)` : ''}
                  </option>
                ))}
              </select>

              <div style={{ marginTop: 10 }}>
                <label className="secondary-btn inline-btn" style={{ cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <Upload size={14} />
                  <span>{uploadingImage ? t('loading') : t('or_upload_new_image')}</span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={handleUploadNewImage}
                    disabled={!selectedFarmId || uploadingImage}
                    style={{ display: 'none' }}
                  />
                </label>
              </div>
            </div>

            {/* Soil Test Selection / Inline Entry */}
            <div style={{ padding: 14, borderRadius: 10, border: '1px solid #e2e8f0', background: '#f8fafc' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
                <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 600 }}>
                  <TestTube size={16} /> {useNewTest ? t('or_enter_new_test') : t('select_existing_test')}
                </label>
                <button
                  type="button"
                  className="text-link"
                  style={{ fontSize: 12, background: 'none', border: 'none', cursor: 'pointer', color: '#15803d', fontWeight: 600 }}
                  onClick={() => setUseNewTest((prev) => !prev)}
                >
                  {useNewTest ? t('select_existing_test') : t('or_enter_new_test')}
                </button>
              </div>

              {!useNewTest ? (
                <select
                  className="form-control"
                  value={selectedTestId}
                  onChange={(e) => setSelectedTestId(e.target.value)}
                  disabled={!selectedFarmId}
                >
                  <option value="">-- None / Skip Soil Test --</option>
                  {farmTests.map((st) => (
                    <option key={st.id} value={st.id}>
                      Test #{st.id} ({new Date(st.tested_at).toLocaleDateString()}) — N:{st.nitrogen} P:{st.phosphorus} K:{st.potassium} pH:{st.ph}
                    </option>
                  ))}
                </select>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8 }}>
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="500"
                    className="form-control"
                    placeholder="N (mg/kg)*"
                    value={newTest.nitrogen}
                    onChange={(e) => setNewTest({ ...newTest, nitrogen: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="500"
                    className="form-control"
                    placeholder="P (mg/kg)*"
                    value={newTest.phosphorus}
                    onChange={(e) => setNewTest({ ...newTest, phosphorus: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="500"
                    className="form-control"
                    placeholder="K (mg/kg)*"
                    value={newTest.potassium}
                    onChange={(e) => setNewTest({ ...newTest, potassium: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="14"
                    className="form-control"
                    placeholder="pH*"
                    value={newTest.ph}
                    onChange={(e) => setNewTest({ ...newTest, ph: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="100"
                    className="form-control"
                    placeholder="OM (%)"
                    value={newTest.organic_matter}
                    onChange={(e) => setNewTest({ ...newTest, organic_matter: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="100"
                    className="form-control"
                    placeholder="Moisture (%)"
                    value={newTest.moisture}
                    onChange={(e) => setNewTest({ ...newTest, moisture: e.target.value })}
                  />
                </div>
              )}
            </div>
          </div>

          <div style={{ marginTop: 18, display: 'flex', justifyContent: 'flex-end' }}>
            <button type="submit" className="primary-btn inline-btn" disabled={generating || !selectedFarmId}>
              <Sparkles size={16} />
              <span>{generating ? t('generating_advisory') : t('generate_advisory')}</span>
            </button>
          </div>
        </form>
      </div>

      {/* Main Unified 8-Section Advisory Report */}
      {activeReport && rpt && (
        <div className="card" style={{ marginBottom: 24 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, borderBottom: '1px solid #e2e8f0', paddingBottom: 14, marginBottom: 18 }}>
            <div>
              <h2 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
                <ClipboardList size={22} color="#15803d" />
                {t('ai_advisory_title')} #{activeReport.id}
              </h2>
              <small style={{ color: '#64748b' }}>
                {rpt.soil_overview?.farm_name} • {new Date(activeReport.created_at).toLocaleString()}
              </small>
            </div>
            <span className={`status-badge ${getStatusClass(activeReport.overall_status)}`}>
              {activeReport.overall_status}
            </span>
          </div>

          {/* 1. Soil Overview */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_soil_overview')}</h3>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 10, background: '#f0fdf4', padding: 14, borderRadius: 10 }}>
              <div><strong>{t('farm_name')}:</strong> {rpt.soil_overview?.farm_name}</div>
              <div><strong>{t('location')}:</strong> {rpt.soil_overview?.location || t('not_specified')}</div>
              <div><strong>AI Soil Class:</strong> {rpt.soil_overview?.ai_predicted_soil_type || 'N/A'} {rpt.soil_overview?.ai_confidence ? `(${rpt.soil_overview.ai_confidence}%)` : ''}</div>
              <div><strong>{t('season_label')}:</strong> {rpt.soil_overview?.season}</div>
              <div><strong>{t('irrigation_label')}:</strong> {rpt.soil_overview?.irrigation_available}</div>
            </div>
          </section>

          {/* 2. Image-Based Observations */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_image_observations')}</h3>
            <div style={{ padding: 14, border: '1px solid #e2e8f0', borderRadius: 10 }}>
              <p><strong>Colour & Appearance:</strong> {rpt.image_observations?.colour_appearance}</p>
              <p><strong>Surface Texture:</strong> {rpt.image_observations?.surface_texture}</p>
              <p><strong>Moisture Visual Cue:</strong> {rpt.image_observations?.moisture_visual_cue}</p>
              <p><strong>Crusting / Compaction Cue:</strong> {rpt.image_observations?.crusting_compaction_cue}</p>
              <p><strong>Debris / Stones Cue:</strong> {rpt.image_observations?.debris_stones_cue}</p>
              <p style={{ fontSize: 12, color: '#64748b', marginTop: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Info size={14} /> {rpt.image_observations?.limitation_note}
              </p>
            </div>
          </section>

          {/* 3. Soil Test Interpretation */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_soil_test_interp')}</h3>
            {rpt.soil_test_interpretation?.test_provided ? (
              <div style={{ overflowX: 'auto' }}>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Parameter</th>
                      <th>Measured</th>
                      <th>Status</th>
                      <th>Interpretation</th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(rpt.soil_test_interpretation.parameters || {}).map(([key, info]) => (
                      <tr key={key}>
                        <td style={{ textTransform: 'capitalize', fontWeight: 600 }}>{key.replace('_', ' ')}</td>
                        <td>{info.value !== null && info.value !== undefined ? `${info.value} ${info.unit}` : 'Not provided'}</td>
                        <td>{info.status}</td>
                        <td>{info.note}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <small style={{ color: '#64748b', display: 'block', marginTop: 6 }}>{rpt.soil_test_interpretation.reference_note}</small>
              </div>
            ) : (
              <p style={{ color: '#64748b' }}>No soil test readings provided.</p>
            )}
          </section>

          {/* 4. Combined Soil Health Assessment */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_combined_assessment')}</h3>
            <div style={{ padding: 14, borderRadius: 10, background: '#f8fafc', border: '1px solid #e2e8f0' }}>
              <p style={{ fontWeight: 600, marginBottom: 8 }}>{rpt.combined_assessment?.summary}</p>
              <ul style={{ margin: 0, paddingLeft: 18 }}>
                {(rpt.combined_assessment?.cross_source_synthesis || []).map((note, idx) => (
                  <li key={idx} style={{ marginBottom: 4 }}>{note}</li>
                ))}
              </ul>
            </div>
          </section>

          {/* 5. Identified Soil Problems */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_identified_problems')}</h3>
            {(rpt.identified_problems || []).length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#166534' }}>
                <CheckCircle2 size={18} /> No major soil problems identified.
              </div>
            ) : (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 10 }}>
                {rpt.identified_problems.map((p, idx) => (
                  <div key={idx} style={{ padding: 12, borderRadius: 8, border: '1px solid #fecaca', background: '#fef2f2' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 600, color: '#991b1b' }}>
                      <span><AlertTriangle size={14} style={{ verticalAlign: 'middle', marginRight: 4 }} />{p.title}</span>
                      <span style={{ fontSize: 12 }}>{p.severity}</span>
                    </div>
                    <p style={{ fontSize: 13, margin: '6px 0 0', color: '#7f1d1d' }}>{p.evidence}</p>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* 6. Recommended Crops */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_recommended_crops')}</h3>
            {(rpt.recommended_crops?.qualifications || []).length > 0 && (
              <div style={{ padding: 10, borderRadius: 8, background: '#fffbeb', border: '1px solid #fde68a', marginBottom: 12, fontSize: 13 }}>
                {(rpt.recommended_crops.qualifications || []).map((q, i) => (
                  <div key={i}>• {q}</div>
                ))}
              </div>
            )}
            <div className="advisory-grid">
              {(rpt.recommended_crops?.crops || []).map((crop, idx) => (
                <div key={idx} className="crop-card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <h4 style={{ margin: 0 }}>{crop.crop_name}</h4>
                    <span style={{ fontSize: 12, fontWeight: 600, padding: '3px 8px', borderRadius: 999, ...getSuitabilityBadgeStyle(crop.suitability) }}>
                      {crop.suitability}
                    </span>
                  </div>
                  <p style={{ fontSize: 13, margin: '8px 0' }}>{crop.why_suitable}</p>
                  <div style={{ fontSize: 12, color: '#334155' }}>
                    <p><strong>Supporting:</strong> {(crop.supporting_characteristics || []).join('; ')}</p>
                    <p><strong>Constraints:</strong> {(crop.affecting_problems || []).join('; ')}</p>
                    <p><strong>Nutrients:</strong> {crop.nutrient_requirements}</p>
                    <p><strong>Pre-cultivation:</strong> {(crop.pre_cultivation_improvements || []).join('; ')}</p>
                  </div>
                </div>
              ))}
            </div>
            <small style={{ color: '#64748b', display: 'block', marginTop: 8 }}>{rpt.recommended_crops?.disclaimer}</small>
          </section>

          {/* 7. Soil Improvement Plan */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_improvement_plan')}</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {(rpt.soil_improvement_plan || []).map((item, idx) => (
                <div key={idx} style={{ padding: 14, borderRadius: 10, border: '1px solid #bbf7d0', background: '#f0fdf4' }}>
                  <h4 style={{ margin: '0 0 8px', color: '#166534' }}>{item.problem}</h4>
                  <p style={{ margin: '4px 0', fontSize: 13 }}><strong>{t('what_to_do')}:</strong> {item.what_to_do}</p>
                  <p style={{ margin: '4px 0', fontSize: 13 }}><strong>{t('why_needed')}:</strong> {item.why_needed}</p>
                  <p style={{ margin: '4px 0', fontSize: 13 }}><strong>{t('how_it_helps')}:</strong> {item.how_it_helps}</p>
                  <p style={{ margin: '4px 0', fontSize: 13 }}><strong>{t('when_to_do')}:</strong> {item.when_to_do}</p>
                  <p style={{ margin: '4px 0', fontSize: 13, color: '#92400e' }}>
                    <ShieldAlert size={13} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                    <strong>{t('precautions')}:</strong> {item.precautions}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* 8. Additional Tests or Information Needed */}
          <section>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_additional_info')}</h3>
            {(rpt.additional_info_needed || []).length === 0 ? (
              <p style={{ color: '#166534' }}>All key soil, location, and crop context inputs were provided.</p>
            ) : (
              <ul style={{ margin: 0, paddingLeft: 18, color: '#475569' }}>
                {rpt.additional_info_needed.map((u, idx) => (
                  <li key={idx} style={{ marginBottom: 4 }}>
                    <HelpCircle size={13} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                    {u}
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}

      {/* Saved Advisory Reports List */}
      <div className="card">
        <h3 style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
          <Layers size={18} /> {t('saved_advisories')} ({savedAdvisories.length})
        </h3>
        {savedAdvisories.length === 0 ? (
          <p style={{ color: '#64748b' }}>{t('no_saved_advisories')}</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {savedAdvisories.map((adv) => (
              <div
                key={adv.id}
                onClick={() => setActiveReport(adv)}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '10px 14px',
                  borderRadius: 8,
                  border: activeReport?.id === adv.id ? '2px solid #16a34a' : '1px solid #e2e8f0',
                  background: activeReport?.id === adv.id ? '#f0fdf4' : '#fff',
                  cursor: 'pointer',
                }}
              >
                <div>
                  <strong>Advisory #{adv.id} — {adv.farm_name || `Farm #${adv.farm_id}`}</strong>
                  <div style={{ fontSize: 12, color: '#64748b', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Clock size={12} /> {new Date(adv.created_at).toLocaleString()}
                    {adv.report_data?.soil_overview?.ai_predicted_soil_type && (
                      <span>• {adv.report_data.soil_overview.ai_predicted_soil_type}</span>
                    )}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span className={`status-badge ${getStatusClass(adv.overall_status)}`}>{adv.overall_status}</span>
                  <button
                    type="button"
                    className="delete-icon-btn"
                    onClick={(e) => handleDeleteAdvisory(adv.id, e)}
                    title={t('delete')}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default CropAdvisory;
