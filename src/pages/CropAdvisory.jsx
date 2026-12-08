import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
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
  ChevronDown,
  ChevronUp,
  FileText,
  Download,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useLanguage } from '../context/useLanguage';
import { useAuth } from '../context/useAuth';
import api from '../api/axios';
import NutrientDeficiencyCard from '../components/NutrientDeficiencyCard';
import NutrientModelInfoPanel from '../components/NutrientModelInfoPanel';
import AiModelInsights from '../components/AiModelInsights';
import FertilizerSchedulePanel from '../components/FertilizerSchedulePanel';
import SpeakAdvisoryButton from '../components/SpeakAdvisoryButton';
import { downloadAuthenticatedPdf } from '../utils/downloadPdf';
import { saveOfflineUserData, loadOfflineUserData } from '../utils/offlineCache';

function CropAdvisory() {
  const { language, t } = useLanguage();
  const { user } = useAuth();
  const navigate = useNavigate();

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
  const [showDetailedReport, setShowDetailedReport] = useState(false);
  const [offlineNotice, setOfflineNotice] = useState(false);

  useEffect(() => {
    let mounted = true;
    async function loadInitial() {
      try {
        const [farmsRes, advRes] = await Promise.allSettled([
          api.get('/api/farms'),
          api.get('/api/advisory'),
        ]);
        if (!mounted) return;

        const bothNetworkFailed =
          farmsRes.status === 'rejected' &&
          !farmsRes.reason?.response &&
          advRes.status === 'rejected' &&
          !advRes.reason?.response;

        if (bothNetworkFailed && user?.id) {
          const cached = loadOfflineUserData(user.id, `advisories_${language}`);
          if (cached?.data) {
            const flist = cached.data.farms || [];
            const alist = cached.data.savedAdvisories || [];
            setFarms(flist);
            setSelectedFarmId((prev) => prev || (flist.length > 0 ? String(flist[0].id) : ''));
            setSavedAdvisories(alist);
            setActiveReport((prev) =>
              prev ? alist.find((a) => a.id === prev.id) || alist[0] || null : alist[0] || null
            );
            setOfflineNotice(true);
            return;
          }
        }

        const flist =
          farmsRes.status === 'fulfilled' && Array.isArray(farmsRes.value.data)
            ? farmsRes.value.data
            : [];
        const alist =
          advRes.status === 'fulfilled' && Array.isArray(advRes.value.data)
            ? advRes.value.data
            : [];

        setFarms(flist);
        setSelectedFarmId((prev) => prev || (flist.length > 0 ? String(flist[0].id) : ''));
        setSavedAdvisories(alist);
        setActiveReport((prev) =>
          prev ? alist.find((a) => a.id === prev.id) || alist[0] || null : alist[0] || null
        );
        setOfflineNotice(false);

        if (user?.id && (farmsRes.status === 'fulfilled' || advRes.status === 'fulfilled')) {
          saveOfflineUserData(user.id, `advisories_${language}`, {
            farms: flist,
            savedAdvisories: alist,
          });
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
  }, [user?.id, language]);

  // Whenever selectedFarmId changes, fetch images and soil tests strictly for THAT farm
  useEffect(() => {
    if (!selectedFarmId) {
      Promise.resolve().then(() => {
        setFarmImages([]);
        setFarmTests([]);
        setSelectedImageId('');
        setSelectedTestId('');
      });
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
      toast.success(t('adv_deleted'));
    } catch {
      toast.error(t('adv_delete_failed'));
    }
  };

  const getLocalizedStatus = (status) => {
    const map = {
      Healthy: 'healthy',
      Moderate: 'moderate',
      'Needs Attention': 'needs_attention',
      Critical: 'critical',
      Poor: 'poor',
    };
    return map[status] ? t(map[status]) : status;
  };

  const getLocalizedSuitability = (tier) => {
    const map = {
      High: 'suitability_badge_high',
      Moderate: 'suitability_badge_moderate',
      Low: 'suitability_badge_low',
    };
    return map[tier] ? t(map[tier]) : tier;
  };

  const getLocalizedSelectDisplay = (val) => {
    const map = {
      Kharif: 'season_kharif',
      Rabi: 'season_rabi',
      Summer: 'season_summer',
      Yes: 'irrigation_yes',
      Limited: 'irrigation_limited',
      No: 'irrigation_no',
      'Not specified': 'not_specified',
    };
    return map[val] ? t(map[val]) : val || t('not_specified');
  };

  const getLocalizedParamLabel = (key) => {
    const map = {
      nitrogen: 'nitrogen',
      phosphorus: 'phosphorus',
      potassium: 'potassium',
      ph: 'ph_level',
      organic_matter: 'organic_matter',
      moisture: 'moisture',
    };
    return map[key] ? t(map[key]) : key.replace('_', ' ');
  };

  const getLocalizedSoilName = (soilType) => {
    if (!soilType) return t('not_provided_label');
    const key = soilType.toLowerCase();
    const translated = t(key);
    return translated !== key ? translated : soilType.replace('_', ' ');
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
      {offlineNotice && (
        <div className="pwa-offline-banner" role="status">
          {t('pwa_offline_cached_notice')}
        </div>
      )}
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
                <option value="">-- {t('adv_skip_image')} --</option>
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
                  <option value="">-- {t('adv_skip_test')} --</option>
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
                    placeholder={t('ph_n_req')}
                    value={newTest.nitrogen}
                    onChange={(e) => setNewTest({ ...newTest, nitrogen: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="500"
                    className="form-control"
                    placeholder={t('ph_p_req')}
                    value={newTest.phosphorus}
                    onChange={(e) => setNewTest({ ...newTest, phosphorus: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="500"
                    className="form-control"
                    placeholder={t('ph_k_req')}
                    value={newTest.potassium}
                    onChange={(e) => setNewTest({ ...newTest, potassium: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="14"
                    className="form-control"
                    placeholder={t('ph_ph_req')}
                    value={newTest.ph}
                    onChange={(e) => setNewTest({ ...newTest, ph: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="100"
                    className="form-control"
                    placeholder={t('ph_om_opt')}
                    value={newTest.organic_matter}
                    onChange={(e) => setNewTest({ ...newTest, organic_matter: e.target.value })}
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="100"
                    className="form-control"
                    placeholder={t('ph_moist_opt')}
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

      {/* Simplified Farmer-First Advisory View (Answers 4 Core Questions + Expandable Details) */}
      {activeReport && rpt && (() => {
        const mlPredCat = rpt.ml_nutrient_deficiency?.predicted_category;
        const farmerIssueMap = {
          'Nitrogen deficiency': t('nd_cat_nitrogen'),
          'Phosphorus deficiency': t('nd_cat_phosphorus'),
          'Potassium deficiency': t('nd_cat_potassium'),
          'Multiple nutrient deficiencies': t('nd_cat_multiple'),
          'No major nutrient deficiency': t('no_major_issue_detected'),
        };
        const mainIssueLabel = mlPredCat
          ? (farmerIssueMap[mlPredCat] || mlPredCat)
          : (rpt.identified_problems?.[0]?.title || t('no_major_issue_detected'));
        const mainIssueDesc = mlPredCat
          ? (rpt.ml_nutrient_deficiency?.agronomic_threshold_flags?.join(' • ') || rpt.ml_nutrient_deficiency?.recommended_actions?.[0] || '')
          : (rpt.identified_problems?.[0]?.evidence || '');
        const hasIssue = mlPredCat
          ? mlPredCat !== 'No major nutrient deficiency'
          : (rpt.identified_problems || []).length > 0;

        return (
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
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <SpeakAdvisoryButton
                text={[
                  `${rpt.soil_overview?.farm_name || ''}.`,
                  rpt.combined_assessment?.summary || '',
                  ...(rpt.soil_improvement_plan || []).slice(0, 3).map((p) => `${p.problem}: ${p.what_to_do}`),
                ]
                  .filter(Boolean)
                  .join(' ')}
              />
              <button
                type="button"
                className="secondary-btn"
                onClick={async () => {
                  try {
                    await downloadAuthenticatedPdf(
                      `/api/advisory/${activeReport.id}/pdf`,
                      `agrinex-advisory-${activeReport.id}.pdf`
                    );
                  } catch {
                    toast.error(t('pdf_download_error'));
                  }
                }}
              >
                <Download size={15} /> {t('pdf_download_btn')}
              </button>
              <span className={`status-badge ${getStatusClass(activeReport.overall_status)}`}>
                {getLocalizedStatus(activeReport.overall_status)}
              </span>
            </div>
          </div>

          {/* Section A & B: 1. Soil Health Status & 2. Main Soil Issue */}
          <div className="advisory-farmer-grid">
            <section className={`advisory-hero-card ${getStatusClass(activeReport.overall_status)}`}>
              <span className="nd-eyebrow">{t('soil_health_status')}</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                {activeReport.overall_status === 'Healthy' ? (
                  <CheckCircle2 size={20} color="#15803d" />
                ) : (
                  <AlertTriangle size={20} color="#b45309" />
                )}
                <h3 style={{ margin: 0 }}>{getLocalizedStatus(activeReport.overall_status)}</h3>
              </div>
              <p style={{ margin: 0, fontSize: '0.9rem', color: '#334155' }}>
                {rpt.combined_assessment?.summary}
              </p>
            </section>

            <section className={`advisory-hero-card ${hasIssue ? 'status-attention' : 'status-healthy'}`}>
              <span className="nd-eyebrow">{t('main_soil_issue')}</span>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                {hasIssue ? (
                  <AlertTriangle size={20} color="#b45309" />
                ) : (
                  <CheckCircle2 size={20} color="#15803d" />
                )}
                <h3 style={{ margin: 0 }}>{mainIssueLabel}</h3>
              </div>
              {mainIssueDesc && (
                <p style={{ margin: 0, fontSize: '0.88rem', color: '#475569' }}>
                  {mainIssueDesc}
                </p>
              )}
            </section>
          </div>

          {/* Section C: 3. Recommended Actions */}
          <section style={{ marginBottom: 22 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('recommended_actions_title')}</h3>
            <div className="advisory-simple-actions">
              {(rpt.soil_improvement_plan || []).slice(0, 4).map((item, idx) => (
                <div key={idx} className="advisory-simple-action-card">
                  <h4 style={{ margin: '0 0 6px', color: '#166534', fontSize: '0.98rem' }}>{item.problem}</h4>
                  <p style={{ margin: '0 0 6px', fontSize: '0.88rem', color: '#0f172a' }}>
                    <strong>{t('what_to_do')}:</strong> {item.what_to_do}
                  </p>
                  <p style={{ margin: 0, fontSize: '0.84rem', color: '#475569' }}>
                    <strong>{t('why_it_helps_label')}:</strong> {item.how_it_helps}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* Section D: 4. Suitable Crops */}
          <section style={{ marginBottom: 20 }}>
            <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('suitable_crops_title')}</h3>
            <div className="advisory-grid">
              {(rpt.recommended_crops?.crops || []).map((crop, idx) => (
                <div key={idx} className="crop-card">
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <h4 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 6 }}>
                      <Sprout size={16} color="#15803d" /> {crop.crop_name}
                    </h4>
                    <span style={{ fontSize: 12, fontWeight: 600, padding: '3px 8px', borderRadius: 999, ...getSuitabilityBadgeStyle(crop.suitability) }}>
                      {getLocalizedSuitability(crop.suitability)}
                    </span>
                  </div>
                  <p style={{ fontSize: 13, margin: '8px 0', color: '#1e293b' }}>{crop.why_suitable}</p>
                  <div style={{ fontSize: 12, color: '#475569' }}>
                    {rpt.soil_overview?.season && rpt.soil_overview.season !== 'Not specified' && (
                      <span><strong>{t('season_label')}:</strong> {getLocalizedSelectDisplay(rpt.soil_overview.season)} • </span>
                    )}
                    <span>{crop.nutrient_requirements}</span>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Quantitative Fertilizer Dosage & Stage-wise Application Schedule */}
          <FertilizerSchedulePanel
            initialSchedule={rpt.fertilizer_schedule}
            soilTestId={activeReport.soil_test_id || null}
            farmId={activeReport.farm_id || null}
            defaultAreaAcres={rpt.soil_overview?.area_acres}
            defaultCrop={rpt.recommended_crops?.crops?.[0]?.crop_name}
            soilType={rpt.soil_overview?.ai_predicted_soil_type}
            irrigationAvailable={activeReport.irrigation_available}
            soilTest={
              activeReport.soil_test_id
                ? null
                : {
                    nitrogen: rpt.soil_test_interpretation?.parameters?.nitrogen?.value,
                    phosphorus: rpt.soil_test_interpretation?.parameters?.phosphorus?.value,
                    potassium: rpt.soil_test_interpretation?.parameters?.potassium?.value,
                    ph: rpt.soil_test_interpretation?.parameters?.ph?.value,
                    organic_matter: rpt.soil_test_interpretation?.parameters?.organic_matter?.value,
                  }
            }
          />

          {/* AI Model Insights: Hybrid Fusion + Grad-CAM + SHAP */}
          <div style={{ marginBottom: 20 }}>
            <AiModelInsights
              soilImageId={activeReport.soil_image_id || null}
              soilTestId={activeReport.soil_test_id || null}
              farmId={activeReport.farm_id || null}
              farmImages={
                String(activeReport.farm_id) === String(selectedFarmId) ? farmImages : null
              }
              readings={
                activeReport.soil_test_id
                  ? null
                  : {
                      nitrogen: rpt.soil_test_interpretation?.parameters?.nitrogen?.value,
                      phosphorus: rpt.soil_test_interpretation?.parameters?.phosphorus?.value,
                      potassium: rpt.soil_test_interpretation?.parameters?.potassium?.value,
                      ph: rpt.soil_test_interpretation?.parameters?.ph?.value,
                      organic_matter: rpt.soil_test_interpretation?.parameters?.organic_matter?.value,
                      moisture: rpt.soil_test_interpretation?.parameters?.moisture?.value,
                    }
              }
            />
          </div>

          {/* Section E: Expandable Detailed Soil Report */}
          <div>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
              <button
                type="button"
                className="agrinex-collapsible-toggle"
                style={{ flex: 1 }}
                onClick={() => setShowDetailedReport((prev) => !prev)}
                aria-expanded={showDetailedReport}
              >
                <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <FileText size={16} />
                  {showDetailedReport ? t('hide_detailed_report') : t('view_detailed_report')}
                </span>
                {showDetailedReport ? <ChevronUp size={17} /> : <ChevronDown size={17} />}
              </button>
              <button
                type="button"
                className="secondary-btn inline-btn"
                onClick={() => navigate('/reports')}
              >
                <FileText size={15} /> {t('go_to_full_reports')}
              </button>
            </div>

            {showDetailedReport && (
              <div style={{ marginTop: 16, paddingTop: 16, borderTop: '1px solid #e2e8f0' }}>
                <section style={{ marginBottom: 20 }}>
                  <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_soil_overview')}</h3>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 10, background: '#f8fafc', padding: 14, borderRadius: 10 }}>
                    <div><strong>{t('farm_name')}:</strong> {rpt.soil_overview?.farm_name}</div>
                    <div><strong>{t('location')}:</strong> {rpt.soil_overview?.location || t('not_specified')}</div>
                    <div><strong>{t('adv_ai_soil_class')}:</strong> {getLocalizedSoilName(rpt.soil_overview?.ai_predicted_soil_type)} {rpt.soil_overview?.ai_confidence ? `(${rpt.soil_overview.ai_confidence}%)` : ''}</div>
                    <div><strong>{t('season_label')}:</strong> {getLocalizedSelectDisplay(rpt.soil_overview?.season)}</div>
                    <div><strong>{t('irrigation_label')}:</strong> {getLocalizedSelectDisplay(rpt.soil_overview?.irrigation_available)}</div>
                  </div>
                </section>

                <section style={{ marginBottom: 20 }}>
                  <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_soil_test_interp')}</h3>
                  {rpt.soil_test_interpretation?.test_provided ? (
                    <div style={{ overflowX: 'auto' }}>
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>{t('adv_col_parameter')}</th>
                            <th>{t('adv_col_measured')}</th>
                            <th>{t('status')}</th>
                            <th>{t('adv_col_interpretation')}</th>
                          </tr>
                        </thead>
                        <tbody>
                          {Object.entries(rpt.soil_test_interpretation.parameters || {}).map(([key, info]) => (
                            <tr key={key}>
                              <td style={{ fontWeight: 600 }}>{getLocalizedParamLabel(key)}</td>
                              <td>{info.value !== null && info.value !== undefined ? `${info.value} ${info.unit}` : t('not_provided_label')}</td>
                              <td>{info.status}</td>
                              <td>{info.note}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      <small style={{ color: '#64748b', display: 'block', marginTop: 6 }}>{rpt.soil_test_interpretation.reference_note}</small>
                      {rpt.ml_nutrient_deficiency && (
                        <>
                          <NutrientDeficiencyCard
                            prediction={rpt.ml_nutrient_deficiency}
                            readings={{
                              nitrogen: rpt.soil_test_interpretation.parameters?.nitrogen?.value,
                              phosphorus: rpt.soil_test_interpretation.parameters?.phosphorus?.value,
                              potassium: rpt.soil_test_interpretation.parameters?.potassium?.value,
                              ph: rpt.soil_test_interpretation.parameters?.ph?.value,
                              organic_matter: rpt.soil_test_interpretation.parameters?.organic_matter?.value,
                              moisture: rpt.soil_test_interpretation.parameters?.moisture?.value,
                            }}
                            timestamp={activeReport.created_at}
                          />
                          <NutrientModelInfoPanel />
                        </>
                      )}
                    </div>
                  ) : (
                    <p style={{ color: '#64748b' }}>{t('adv_no_test_provided')}</p>
                  )}
                </section>

                <section style={{ marginBottom: 20 }}>
                  <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_image_observations')}</h3>
                  <div style={{ padding: 14, border: '1px solid #e2e8f0', borderRadius: 10 }}>
                    <p><strong>{t('adv_obs_colour')}:</strong> {rpt.image_observations?.colour_appearance}</p>
                    <p><strong>{t('adv_obs_texture')}:</strong> {rpt.image_observations?.surface_texture}</p>
                    <p><strong>{t('adv_obs_moisture')}:</strong> {rpt.image_observations?.moisture_visual_cue}</p>
                    <p><strong>{t('adv_obs_crusting')}:</strong> {rpt.image_observations?.crusting_compaction_cue}</p>
                    <p><strong>{t('adv_obs_debris')}:</strong> {rpt.image_observations?.debris_stones_cue}</p>
                    <p style={{ fontSize: 12, color: '#64748b', marginTop: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                      <Info size={14} /> {rpt.image_observations?.limitation_note}
                    </p>
                  </div>
                </section>

                <section style={{ marginBottom: 20 }}>
                  <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_combined_assessment')}</h3>
                  <div style={{ padding: 14, borderRadius: 10, background: '#f8fafc', border: '1px solid #e2e8f0' }}>
                    <ul style={{ margin: 0, paddingLeft: 18 }}>
                      {(rpt.combined_assessment?.cross_source_synthesis || []).map((note, idx) => (
                        <li key={idx} style={{ marginBottom: 4 }}>{note}</li>
                      ))}
                    </ul>
                  </div>
                </section>

                <section style={{ marginBottom: 20 }}>
                  <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_improvement_plan')}</h3>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {(rpt.soil_improvement_plan || []).map((item, idx) => (
                      <div key={idx} style={{ padding: 12, borderRadius: 10, border: '1px solid #bbf7d0', background: '#f0fdf4' }}>
                        <h4 style={{ margin: '0 0 6px', color: '#166534' }}>{item.problem}</h4>
                        <p style={{ margin: '4px 0', fontSize: 13 }}><strong>{t('what_to_do')}:</strong> {item.what_to_do}</p>
                        <p style={{ margin: '4px 0', fontSize: 13 }}><strong>{t('why_needed')}:</strong> {item.why_needed}</p>
                        <p style={{ margin: '4px 0', fontSize: 13 }}><strong>{t('when_to_do')}:</strong> {item.when_to_do}</p>
                        <p style={{ margin: '4px 0', fontSize: 13, color: '#92400e' }}>
                          <ShieldAlert size={13} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                          <strong>{t('precautions')}:</strong> {item.precautions}
                        </p>
                      </div>
                    ))}
                  </div>
                </section>

                <section>
                  <h3 style={{ color: '#166534', marginBottom: 10 }}>{t('sec_additional_info')}</h3>
                  {(rpt.additional_info_needed || []).length === 0 ? (
                    <p style={{ color: '#166534' }}>{t('adv_all_inputs_provided')}</p>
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
          </div>
        </div>
        );
      })()}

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
                  <strong>{t('advisory_item_prefix')} #{adv.id} — {adv.farm_name || `${t('farm_item_prefix')} #${adv.farm_id}`}</strong>
                  <div style={{ fontSize: 12, color: '#64748b', display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Clock size={12} /> {new Date(adv.created_at).toLocaleString()}
                    {adv.report_data?.soil_overview?.ai_predicted_soil_type && (
                      <span>• {getLocalizedSoilName(adv.report_data.soil_overview.ai_predicted_soil_type)}</span>
                    )}
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <span className={`status-badge ${getStatusClass(adv.overall_status)}`}>{getLocalizedStatus(adv.overall_status)}</span>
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
