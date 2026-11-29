import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Upload,
  Camera,
  Image as ImageIcon,
  Trash2,
  Cpu,
  Maximize2,
  X,
  RefreshCw,
  Sparkles,
  Brain,
  Info,
  AlertCircle,
  Layers,
  MapPin,
  TestTube,
  Filter,
  ImageOff,
  Sprout,
  Eye,
  ArrowRight,
  Calendar,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useLanguage } from '../context/LanguageContext';
import { useAuth } from '../context/AuthContext';
import api from '../api/axios';
import CameraCapture from '../components/CameraCapture';
import SoilImprovementSection from '../components/SoilImprovementSection';

const ALLOWED_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp'];
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10MB

function SoilImageUpload() {
  const { t, language } = useLanguage();
  const { token } = useAuth();
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [uploadMode, setUploadMode] = useState('file'); // 'file' | 'camera'
  const [farms, setFarms] = useState([]);
  const [selectedFarmId, setSelectedFarmId] = useState('');
  const [availableSoilTests, setAvailableSoilTests] = useState([]);
  const [selectedSoilTestId, setSelectedSoilTestId] = useState('');
  const [selectedFile, setSelectedFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [processingId, setProcessingId] = useState(null);
  const [images, setImages] = useState([]);
  const [loadingImages, setLoadingImages] = useState(true);
  const [viewingImage, setViewingImage] = useState(null);
  const [galleryFilterFarm, setGalleryFilterFarm] = useState('');
  const [brokenImages, setBrokenImages] = useState({});

  // Tabbed Result States
  const [activeResultTab, setActiveResultTab] = useState('overview'); // 'overview' | 'visual' | 'improvement' | 'crops'
  const [modalTab, setModalTab] = useState('overview');
  const [classificationResult, setClassificationResult] = useState(null);
  const [classificationError, setClassificationError] = useState(null);
  const [galleryClassifyingId, setGalleryClassifyingId] = useState(null);

  // Load farms & initial user images
  useEffect(() => {
    let mounted = true;
    async function loadInitialData() {
      try {
        const [farmsRes, imagesRes] = await Promise.allSettled([
          api.get('/api/farms'),
          api.get('/api/images'),
        ]);
        if (!mounted) return;
        if (farmsRes.status === 'fulfilled' && Array.isArray(farmsRes.value.data)) {
          setFarms(farmsRes.value.data);
          if (farmsRes.value.data.length > 0) {
            setSelectedFarmId(String(farmsRes.value.data[0].id));
          }
        }
        if (imagesRes.status === 'fulfilled' && Array.isArray(imagesRes.value.data)) {
          setImages(imagesRes.value.data);
        }
      } catch (err) {
        console.error('Error loading image upload data', err);
      } finally {
        if (mounted) setLoadingImages(false);
      }
    }
    loadInitialData();
    return () => {
      mounted = false;
    };
  }, []);

  // Load available soil tests for selected farm
  useEffect(() => {
    if (!selectedFarmId) {
      setAvailableSoilTests([]);
      setSelectedSoilTestId('');
      return;
    }
    api
      .get(`/api/soil-tests?farm_id=${selectedFarmId}`)
      .then((res) => {
        if (Array.isArray(res.data)) {
          setAvailableSoilTests(res.data);
        }
      })
      .catch((err) => {
        console.error('Error fetching farm soil tests', err);
        setAvailableSoilTests([]);
      });
  }, [selectedFarmId]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const validateFile = (file) => {
    if (!file) return false;
    const ext = file.name.split('.').pop()?.toLowerCase();
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      toast.error(`Invalid file format .${ext}. Only JPG, JPEG, PNG, and WEBP are allowed.`);
      return false;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      toast.error(`File is too large (${(file.size / (1024 * 1024)).toFixed(1)}MB). Max size is 10MB.`);
      return false;
    }
    return true;
  };

  const handleFileSelection = (file) => {
    if (validateFile(file)) {
      setSelectedFile(file);
      setClassificationResult(null);
      setClassificationError(null);
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setPreviewUrl(URL.createObjectURL(file));
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelection(e.dataTransfer.files[0]);
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => setIsDragging(false);

  const handleUploadAndAnalyze = async (e) => {
    if (e) e.preventDefault();
    if (!selectedFarmId) {
      toast.error(t('select_farm_required'));
      return;
    }
    if (!selectedFile) {
      toast.error(t('select_image'));
      return;
    }

    const formData = new FormData();
    formData.append('file', selectedFile);
    formData.append('farm_id', selectedFarmId);
    if (selectedSoilTestId) {
      formData.append('soil_test_id', selectedSoilTestId);
    }

    try {
      setUploading(true);
      setClassificationError(null);
      const res = await api.post('/api/images/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const uploadedImage = res.data;
      toast.success(t('upload_success'));

      if (uploadedImage.latest_analysis) {
        setClassificationResult(uploadedImage.latest_analysis);
        setActiveResultTab('overview');
        toast.success(
          `${t('predicted_soil')}: ${uploadedImage.latest_analysis.predicted_soil_name} (${uploadedImage.latest_analysis.confidence}%)`
        );
      }

      setImages((prev) => [uploadedImage, ...prev]);
      setSelectedFile(null);
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setPreviewUrl(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
    } catch (err) {
      const msg = err.response?.data?.detail || t('upload_error');
      setClassificationError(msg);
      toast.error(msg);
    } finally {
      setUploading(false);
    }
  };

  const handleClassifyStoredImage = async (img) => {
    try {
      setGalleryClassifyingId(img.id);
      const res = await api.post(`/api/images/${img.id}/classify`);
      toast.success(`${img.original_filename}: ${res.data.predicted_soil_name} (${res.data.confidence}%)`);
      setImages((prev) =>
        prev.map((item) => (item.id === img.id ? { ...item, latest_analysis: res.data } : item))
      );
      if (viewingImage && viewingImage.id === img.id) {
        setViewingImage((prev) => ({ ...prev, latest_analysis: res.data }));
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to classify stored image.');
    } finally {
      setGalleryClassifyingId(null);
    }
  };

  const handleProcessImage = async (id) => {
    try {
      setProcessingId(id);
      const res = await api.post(`/api/images/${id}/process`);
      toast.success('OpenCV CLAHE image preprocessing completed!');
      const updated = { ...res.data, _timestamp: Date.now() };
      setImages((prev) => prev.map((img) => (img.id === id ? updated : img)));
      if (viewingImage && viewingImage.id === id) {
        setViewingImage(updated);
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Image preprocessing failed');
    } finally {
      setProcessingId(null);
    }
  };

  const handleDeleteImage = async (id) => {
    if (!window.confirm(t('confirm_delete'))) return;
    try {
      await api.delete(`/api/images/${id}`);
      toast.success(t('image_deleted'));
      setImages((prev) => prev.filter((img) => img.id !== id));
      if (viewingImage && viewingImage.id === id) setViewingImage(null);
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Failed to delete image');
    }
  };

  const getImageUrl = (imgId, isProcessed = false, ts) => {
    const endpoint = isProcessed ? 'processed' : 'file';
    const currentToken = token || localStorage.getItem('token');
    return `http://localhost:8000/api/images/${imgId}/${endpoint}?token=${encodeURIComponent(currentToken || '')}${
      ts ? `&ts=${ts}` : ''
    }`;
  };

  const getFarmDisplayName = (farmId) => {
    if (!farmId) return t('no_farm_selected');
    const f = farms.find((farm) => farm.id === farmId);
    if (!f) return `Farm #${farmId}`;
    return f.farm_name + (f.field_name ? ` (${f.field_name})` : '');
  };

  const getSoilDisplayName = (analysis) => {
    if (!analysis) return '';
    if (language === 'gu' && analysis.soil_info?.name_gu) return analysis.soil_info.name_gu;
    return analysis.predicted_soil_name || analysis.predicted_soil_type?.replace('_', ' ');
  };

  const filteredGalleryImages = galleryFilterFarm
    ? images.filter((img) => String(img.farm_id) === String(galleryFilterFarm))
    : images;

  const renderTabbedAnalysis = (analysis, currentTab, setCurrentTab, matchedSoilTest) => {
    if (!analysis) return null;
    const confidenceTier = analysis.confidence >= 70 ? 'high' : analysis.confidence >= 50 ? 'medium' : 'low';

    return (
      <div className="agrinex-result-panel">
        <div className="agrinex-result-top">
          <div>
            <span className="agrinex-soil-eyebrow">{t('predicted_soil')}</span>
            <h3 className="agrinex-soil-heading">{getSoilDisplayName(analysis)}</h3>
          </div>
          <div className="agrinex-result-badges">
            <span className={`ai-confidence-pill ${confidenceTier}`}>
              <Brain size={15} /> {analysis.confidence}% {t('confidence')}
            </span>
            <span className="ai-model-tag">{analysis.model_name || t('ai_model_name')}</span>
          </div>
        </div>

        {/* Clean 4-Tab Navigation */}
        <div className="agrinex-tabs-bar" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={currentTab === 'overview'}
            className={`agrinex-tab-btn ${currentTab === 'overview' ? 'active' : ''}`}
            onClick={() => setCurrentTab('overview')}
          >
            <Info size={14} /> {t('tab_overview')}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={currentTab === 'visual'}
            className={`agrinex-tab-btn ${currentTab === 'visual' ? 'active' : ''}`}
            onClick={() => setCurrentTab('visual')}
          >
            <Layers size={14} /> {t('tab_visual')}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={currentTab === 'improvement'}
            className={`agrinex-tab-btn ${currentTab === 'improvement' ? 'active' : ''}`}
            onClick={() => setCurrentTab('improvement')}
          >
            <Sprout size={14} /> {t('tab_improvement')}
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={currentTab === 'crops'}
            className={`agrinex-tab-btn ${currentTab === 'crops' ? 'active' : ''}`}
            onClick={() => setCurrentTab('crops')}
          >
            <Sparkles size={14} /> {t('tab_crops')}
          </button>
        </div>

        <div className="agrinex-tab-body">
          {currentTab === 'overview' && (
            <div className="agrinex-tab-pane">
              {analysis.soil_info && (
                <div className="agrinex-info-box">
                  <strong>{t('characteristics')}</strong>
                  <p>{analysis.soil_info.characteristics}</p>
                </div>
              )}

              {(analysis.confidence_warning || analysis.quality_warning) && (
                <div className="agrinex-notice warning">
                  <AlertCircle size={17} />
                  <div>
                    <strong>{t('quality_reliability_notice') || 'Quality / Reliability Notice'}: </strong>
                    <span>{analysis.confidence_warning || analysis.quality_warning}</span>
                  </div>
                </div>
              )}

              <div className="agrinex-notice info">
                <Info size={16} />
                <div>
                  <strong>{t('ml_disclaimer_title')}: </strong>
                  <span>{analysis.disclaimer}</span>
                </div>
              </div>
            </div>
          )}

          {currentTab === 'visual' && (
            <div className="agrinex-tab-pane">
              {analysis.probabilities && (
                <div className="ai-probabilities-list">
                  <div className="agrinex-sublabel">{t('probability_breakdown')} (7 Classes)</div>
                  {Object.entries(analysis.probabilities).map(([clsName, probVal]) => {
                    const isWinner =
                      clsName === analysis.predicted_soil_type || clsName === analysis.predicted_soil;
                    return (
                      <div key={clsName} className="prob-row">
                        <span className={`prob-label ${isWinner ? 'highlight' : ''}`}>
                          {clsName.replace('_', ' ')}
                        </span>
                        <div className="prob-track">
                          <div
                            className={`prob-fill ${isWinner ? 'winner' : ''}`}
                            style={{ width: `${Math.min(100, Math.max(0, probVal))}%` }}
                          />
                        </div>
                        <span className={`prob-value ${isWinner ? 'highlight' : ''}`}>{probVal}%</span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {currentTab === 'improvement' && (
            <div className="agrinex-tab-pane">
              <SoilImprovementSection
                soilType={analysis.predicted_soil_type || analysis.predicted_soil}
                soilTest={matchedSoilTest}
              />
            </div>
          )}

          {currentTab === 'crops' && (
            <div className="agrinex-tab-pane">
              {analysis.soil_info && (
                <div className="agrinex-info-box">
                  <strong>{t('suitable_crops')}</strong>
                  <p>{analysis.soil_info.typical_crops}</p>
                </div>
              )}
              <div style={{ marginTop: 12 }}>
                <button
                  type="button"
                  className="secondary-btn inline-btn"
                  onClick={() => navigate('/crop-advisory')}
                >
                  <Sprout size={15} /> {t('ai_advisory_title')} <ArrowRight size={14} />
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    );
  };

  const activeSoilTest =
    availableSoilTests.find((st) => String(st.id) === String(selectedSoilTestId)) ||
    availableSoilTests[0] ||
    null;

  return (
    <div className="page-container agrinex-upload-page">
      {/* 1. Friendly Farmer-First Page Heading */}
      <div className="agrinex-hero-header">
        <div>
          <h1 className="agrinex-hero-title">{t('upload_hero_title')}</h1>
          <p className="agrinex-hero-subtitle">{t('upload_hero_subtitle')}</p>
        </div>
      </div>

      {/* 2. Compact Upload Workspace */}
      <section className="agrinex-workspace-card">
        <div className="agrinex-selectors-row">
          <div className="form-group">
            <label htmlFor="farm_select" className="agrinex-field-label">
              <MapPin size={15} /> {t('select_farm')} <span className="req-star">*</span>
            </label>
            <select
              id="farm_select"
              value={selectedFarmId}
              onChange={(e) => setSelectedFarmId(e.target.value)}
              className="form-control agrinex-touch-input"
              required
            >
              <option value="">-- {t('select_farm')} --</option>
              {farms.map((farm) => (
                <option key={farm.id} value={farm.id}>
                  {farm.farm_name} {farm.field_name ? `(${farm.field_name})` : ''} — {farm.location || 'Field'}
                </option>
              ))}
            </select>
            {farms.length === 0 && (
              <small className="agrinex-hint-warn">
                {t('no_farms')}
              </small>
            )}
          </div>

          <div className="form-group">
            <label htmlFor="soil_test_select" className="agrinex-field-label">
              <TestTube size={15} /> {t('link_soil_test')}
            </label>
            <select
              id="soil_test_select"
              value={selectedSoilTestId}
              onChange={(e) => setSelectedSoilTestId(e.target.value)}
              className="form-control agrinex-touch-input"
              disabled={!selectedFarmId || availableSoilTests.length === 0}
            >
              <option value="">-- {t('optional')} --</option>
              {availableSoilTests.map((st) => (
                <option key={st.id} value={st.id}>
                  Test #{st.id} ({new Date(st.tested_at).toLocaleDateString()}) • pH {st.ph} • {st.status}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Segmented Mode Switcher */}
        <div className="agrinex-mode-pills">
          <button
            type="button"
            className={`agrinex-pill-btn ${uploadMode === 'file' ? 'active' : ''}`}
            onClick={() => setUploadMode('file')}
          >
            <Upload size={16} /> {t('file_upload')}
          </button>
          <button
            type="button"
            className={`agrinex-pill-btn ${uploadMode === 'camera' ? 'active' : ''}`}
            onClick={() => setUploadMode('camera')}
          >
            <Camera size={16} /> {t('live_camera')}
          </button>
        </div>

        {uploadMode === 'camera' ? (
          <CameraCapture
            onPhotoSelected={(capturedFile) => {
              handleFileSelection(capturedFile);
              setUploadMode('file');
              toast.success(t('captured_preview'));
            }}
            onClose={() => setUploadMode('file')}
          />
        ) : (
          <form onSubmit={handleUploadAndAnalyze}>
            <div
              className={`agrinex-dropzone ${isDragging ? 'dragging' : ''} ${selectedFile ? 'has-file' : ''}`}
              onDrop={handleDrop}
              onDragOver={handleDragOver}
              onDragLeave={handleDragLeave}
              onClick={() => fileInputRef.current?.click()}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                onChange={(e) => {
                  if (e.target.files && e.target.files[0]) {
                    handleFileSelection(e.target.files[0]);
                  }
                }}
                style={{ display: 'none' }}
              />

              {previewUrl ? (
                <div className="agrinex-preview-box">
                  <img src={previewUrl} alt={t('image_preview')} className="agrinex-preview-img" />
                  <div className="agrinex-preview-meta">
                    <strong>{selectedFile?.name}</strong>
                    <span>{(selectedFile?.size / (1024 * 1024)).toFixed(2)} MB</span>
                  </div>
                </div>
              ) : (
                <div className="agrinex-drop-prompt">
                  <div className="agrinex-drop-icon-circle">
                    <Upload size={26} />
                  </div>
                  <h4>{t('drag_drop')}</h4>
                  <p>{t('supported_formats')}</p>
                  <button
                    type="button"
                    className="agrinex-camera-shortcut"
                    onClick={(e) => {
                      e.stopPropagation();
                      setUploadMode('camera');
                    }}
                  >
                    <Camera size={16} /> {t('open_camera')}
                  </button>
                </div>
              )}
            </div>

            <div className="agrinex-upload-actions">
              {selectedFile && (
                <button
                  type="button"
                  className="secondary-btn agrinex-touch-btn"
                  onClick={() => {
                    setSelectedFile(null);
                    setClassificationResult(null);
                    setClassificationError(null);
                    if (previewUrl) URL.revokeObjectURL(previewUrl);
                    setPreviewUrl(null);
                    if (fileInputRef.current) fileInputRef.current.value = '';
                  }}
                  disabled={uploading}
                >
                  {t('cancel')}
                </button>
              )}
              <button
                type="submit"
                className="primary-btn agrinex-primary-cta"
                disabled={!selectedFile || !selectedFarmId || uploading}
              >
                {uploading ? (
                  <>
                    <span className="btn-spinner"></span> {t('analyzing_soil')}
                  </>
                ) : (
                  <>
                    <Sparkles size={17} /> {t('analyze_my_soil')}
                  </>
                )}
              </button>
            </div>
          </form>
        )}

        {classificationError && (
          <div className="agrinex-notice error" style={{ marginTop: 14 }}>
            <AlertCircle size={16} />
            <span>{classificationError}</span>
          </div>
        )}
      </section>

      {/* 3. Concise Tabbed Analysis Result */}
      {classificationResult && renderTabbedAnalysis(classificationResult, activeResultTab, setActiveResultTab, activeSoilTest)}

      {/* 4. Compact Recent Soil Analyses Gallery */}
      <section className="agrinex-recent-section">
        <div className="agrinex-recent-header">
          <div>
            <h2>{t('recent_soil_analyses')}</h2>
            <p>{t('recent_analyses_subtitle')}</p>
          </div>
          <div className="agrinex-filter-wrap">
            <Filter size={14} />
            <select
              value={galleryFilterFarm}
              onChange={(e) => setGalleryFilterFarm(e.target.value)}
              className="form-control agrinex-filter-select"
              aria-label={t('all_farms')}
            >
              <option value="">{t('all_farms')} ({images.length})</option>
              {farms.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.farm_name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {loadingImages ? (
          <div className="loading-center">
            <div className="spinner"></div>
            <p>{t('loading')}</p>
          </div>
        ) : filteredGalleryImages.length === 0 ? (
          <div className="agrinex-empty-gallery">
            <ImageIcon size={34} />
            <p>{t('no_images')}</p>
          </div>
        ) : (
          <div className="agrinex-compact-grid">
            {filteredGalleryImages.map((img) => {
              const analysis = img.latest_analysis;
              const isUnavailable = img.file_available === false || brokenImages[`orig_${img.id}`];

              return (
                <div key={img.id} className="agrinex-compact-card">
                  <div
                    className="agrinex-compact-thumb"
                    onClick={() => {
                      setModalTab('overview');
                      setViewingImage(img);
                    }}
                  >
                    {isUnavailable ? (
                      <div className="agrinex-thumb-missing" title={t('image_file_unavailable')}>
                        <ImageOff size={20} />
                      </div>
                    ) : (
                      <img
                        src={getImageUrl(img.id, false, img._timestamp)}
                        alt={img.original_filename}
                        loading="lazy"
                        onError={() => setBrokenImages((prev) => ({ ...prev, [`orig_${img.id}`]: true }))}
                      />
                    )}
                  </div>

                  <div className="agrinex-compact-info">
                    <div className="agrinex-compact-title-row">
                      <span className="agrinex-compact-filename" title={img.original_filename}>
                        {img.original_filename}
                      </span>
                      {analysis ? (
                        <span className="agrinex-mini-soil-badge">
                          {getSoilDisplayName(analysis)} • {analysis.confidence}%
                        </span>
                      ) : (
                        <span className="agrinex-mini-pending-badge">{t('pending_analysis')}</span>
                      )}
                    </div>

                    <div className="agrinex-compact-meta">
                      <span><MapPin size={12} /> {getFarmDisplayName(img.farm_id)}</span>
                      <span><Calendar size={12} /> {new Date(img.uploaded_at).toLocaleDateString()}</span>
                      {img.processed_path && <span className="agrinex-opencv-dot">OpenCV</span>}
                    </div>

                    <div className="agrinex-compact-actions">
                      <button
                        type="button"
                        className="agrinex-act-btn"
                        onClick={() => {
                          setModalTab('overview');
                          setViewingImage(img);
                        }}
                      >
                        <Eye size={13} /> {t('view_details')}
                      </button>
                      <button
                        type="button"
                        className="agrinex-act-btn"
                        onClick={() => handleClassifyStoredImage(img)}
                        disabled={galleryClassifyingId === img.id || img.file_available === false}
                        title={img.file_available === false ? t('image_file_unavailable') : t('reanalyze')}
                      >
                        <RefreshCw size={13} /> {galleryClassifyingId === img.id ? '...' : t('reanalyze')}
                      </button>
                      <button
                        type="button"
                        className="agrinex-act-btn"
                        onClick={() => handleProcessImage(img.id)}
                        disabled={processingId === img.id || img.file_available === false}
                        title={img.file_available === false ? t('image_file_unavailable') : t('process_image')}
                      >
                        <Cpu size={13} /> {processingId === img.id ? '...' : t('run_opencv')}
                      </button>
                      <button
                        type="button"
                        className="agrinex-act-btn danger"
                        onClick={() => handleDeleteImage(img.id)}
                        title={t('delete')}
                      >
                        <Trash2 size={13} />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Full Comparison & Tabbed Analysis Modal */}
      {viewingImage && (
        <div className="image-modal-backdrop" onClick={() => setViewingImage(null)}>
          <div className="image-modal-content" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 940 }}>
            <div className="image-modal-header">
              <div>
                <h3>{viewingImage.original_filename}</h3>
                <small style={{ color: '#64748b' }}>
                  {getFarmDisplayName(viewingImage.farm_id)} • {(viewingImage.file_size / 1024).toFixed(1)} KB
                </small>
              </div>
              <button className="modal-close-btn" onClick={() => setViewingImage(null)} aria-label={t('cancel')}>
                <X size={20} />
              </button>
            </div>

            <div className="modal-comparison-grid">
              <div className="modal-image-col">
                <div className="col-header">
                  <span className="badge-tag original-tag">{t('original')}</span>
                </div>
                <div className="modal-img-wrapper">
                  {viewingImage.file_available === false || brokenImages[`modal_orig_${viewingImage.id}`] ? (
                    <div className="modal-unprocessed-box" style={{ color: '#94a3b8' }}>
                      <ImageOff size={36} />
                      <p>{t('image_file_unavailable')}</p>
                    </div>
                  ) : (
                    <img
                      src={getImageUrl(viewingImage.id, false, viewingImage._timestamp)}
                      alt={t('original')}
                      onError={() => setBrokenImages((prev) => ({ ...prev, [`modal_orig_${viewingImage.id}`]: true }))}
                    />
                  )}
                </div>
              </div>

              <div className="modal-image-col">
                <div className="col-header">
                  <span className="badge-tag processed-tag">{t('processed')} (OpenCV)</span>
                </div>
                <div className="modal-img-wrapper">
                  {viewingImage.processed_path ? (
                    viewingImage.processed_available === false || brokenImages[`modal_proc_${viewingImage.id}`] ? (
                      <div className="modal-unprocessed-box" style={{ color: '#94a3b8' }}>
                        <ImageOff size={36} />
                        <p>{t('image_file_unavailable')}</p>
                      </div>
                    ) : (
                      <img
                        src={getImageUrl(viewingImage.id, true, viewingImage._timestamp)}
                        alt={t('processed')}
                        onError={() => setBrokenImages((prev) => ({ ...prev, [`modal_proc_${viewingImage.id}`]: true }))}
                      />
                    )
                  ) : (
                    <div className="modal-unprocessed-box">
                      <Cpu size={32} />
                      <button
                        className="primary-btn inline-btn"
                        onClick={() => handleProcessImage(viewingImage.id)}
                        disabled={processingId === viewingImage.id || viewingImage.file_available === false}
                      >
                        {processingId === viewingImage.id ? t('loading') : t('process_image')}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {viewingImage.latest_analysis ? (
              <div style={{ marginTop: 18 }}>
                {renderTabbedAnalysis(
                  viewingImage.latest_analysis,
                  modalTab,
                  setModalTab,
                  String(viewingImage.farm_id) === String(selectedFarmId)
                    ? availableSoilTests.find((st) => String(st.id) === String(viewingImage.soil_test_id)) ||
                        availableSoilTests[0] ||
                        null
                    : null
                )}
              </div>
            ) : (
              <div style={{ textAlign: 'center', marginTop: 16 }}>
                <button
                  type="button"
                  className="primary-btn inline-btn"
                  onClick={() => handleClassifyStoredImage(viewingImage)}
                  disabled={galleryClassifyingId === viewingImage.id || viewingImage.file_available === false}
                >
                  <Sparkles size={16} /> {t('classify_soil')}
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default SoilImageUpload;
