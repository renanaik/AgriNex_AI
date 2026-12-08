import { useState, useEffect, useRef } from 'react';
import {
  Upload,
  Camera,
  Image as ImageIcon,
  Trash2,
  Cpu,
  X,
  RefreshCw,
  Sparkles,
  Info,
  AlertCircle,
  MapPin,
  TestTube,
  Filter,
  ImageOff,
  Eye,
  Calendar,
  Download,
  CheckCircle2,
  FlipHorizontal2,
  FlipVertical2,
  RotateCw,
  Sun,
  Scissors,
  RotateCcw,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useLanguage } from '../context/useLanguage';
import api from '../api/axios';
import CameraCapture from '../components/CameraCapture';
import SoilImprovementSection from '../components/SoilImprovementSection';
import AiModelInsights from '../components/AiModelInsights';
import AuthenticatedImage from '../components/AuthenticatedImage';

const ALLOWED_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp'];
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10MB

const DEFAULT_PREPROCESSING_OPS = {
  color_correction: false,
  background_removal: false,
  flip_horizontal: false,
  flip_vertical: false,
  rotate_90_steps: 0,
  brightness: 0,
};

function hasAnyOperationSelected(ops) {
  return Boolean(
    ops.color_correction ||
      ops.background_removal ||
      ops.flip_horizontal ||
      ops.flip_vertical ||
      ops.rotate_90_steps > 0 ||
      ops.brightness !== 0
  );
}

function SoilImageUpload() {
  const { t, language } = useLanguage();
  const fileInputRef = useRef(null);

  const [uploadMode, setUploadMode] = useState('file'); // 'file' | 'camera'
  const [farms, setFarms] = useState([]);
  const [selectedFarmId, setSelectedFarmId] = useState('');
  const [availableSoilTests, setAvailableSoilTests] = useState([]);
  const [selectedSoilTestId, setSelectedSoilTestId] = useState('');
  const [isDragging, setIsDragging] = useState(false);

  // Explicit Side-by-Side Workspace State
  const [originalImage, setOriginalImage] = useState(null);
  const [processedImage, setProcessedImage] = useState(null);
  const [selectedPreprocessingOperations, setSelectedPreprocessingOperations] = useState({
    ...DEFAULT_PREPROCESSING_OPS,
  });
  const [processingStatus, setProcessingStatus] = useState({ state: 'idle', message: '' });
  const [activePreview, setActivePreview] = useState('processed'); // 'processed' | 'original'

  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [downloadingProcessed, setDownloadingProcessed] = useState(false);

  const [images, setImages] = useState([]);
  const [loadingImages, setLoadingImages] = useState(true);
  const [viewingImage, setViewingImage] = useState(null);
  const [galleryFilterFarm, setGalleryFilterFarm] = useState('');
  const [brokenImages, setBrokenImages] = useState({});
  const [galleryClassifyingId, setGalleryClassifyingId] = useState(null);
  const [galleryProcessingId, setGalleryProcessingId] = useState(null);

  const [classificationResult, setClassificationResult] = useState(null);
  const [classificationError, setClassificationError] = useState(null);
  const [showTechnicalDetails, setShowTechnicalDetails] = useState(false);

  // Derived version to send to the classifier: 'processed' when preprocessing is applied & active, else 'original'
  const analysisImage =
    processedImage && hasAnyOperationSelected(selectedPreprocessingOperations)
      ? 'processed'
      : 'original';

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
            setSelectedFarmId((prev) => prev || String(farmsRes.value.data[0].id));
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
  }, [language]);

  // Load available soil tests for selected farm
  useEffect(() => {
    if (!selectedFarmId) {
      Promise.resolve().then(() => {
        setAvailableSoilTests([]);
        setSelectedSoilTestId('');
      });
      return;
    }
    api
      .get(`/api/soil-tests?farm_id=${selectedFarmId}`)
      .then((res) => {
        if (Array.isArray(res.data)) {
          setAvailableSoilTests(res.data);
        }
      })
      .catch(() => {
        setAvailableSoilTests([]);
      });
  }, [selectedFarmId]);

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

  const uploadSoilFile = async (file) => {
    if (!selectedFarmId) {
      toast.error(t('select_farm_required'));
      return;
    }
    if (!validateFile(file)) return;

    const formData = new FormData();
    formData.append('file', file);
    formData.append('farm_id', selectedFarmId);
    formData.append('auto_analyze', 'false');
    if (selectedSoilTestId) {
      formData.append('soil_test_id', selectedSoilTestId);
    }

    try {
      setUploading(true);
      setClassificationError(null);
      setClassificationResult(null);
      setProcessingStatus({ state: 'idle', message: '' });

      const res = await api.post('/api/images/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const uploaded = { ...res.data, _timestamp: Date.now() };
      setOriginalImage(uploaded);
      setProcessedImage(null);
      setSelectedPreprocessingOperations({ ...DEFAULT_PREPROCESSING_OPS });
      setActivePreview('processed');
      setImages((prev) => [uploaded, ...prev]);
      toast.success(t('upload_success'));
    } catch (err) {
      const msg = err.response?.data?.detail || t('upload_error');
      setClassificationError(msg);
      toast.error(msg);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleReplaceImage = () => {
    setOriginalImage(null);
    setProcessedImage(null);
    setSelectedPreprocessingOperations({ ...DEFAULT_PREPROCESSING_OPS });
    setProcessingStatus({ state: 'idle', message: '' });
    setClassificationResult(null);
    setClassificationError(null);
    setActivePreview('processed');
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      uploadSoilFile(e.dataTransfer.files[0]);
    }
  };

  const applyPreprocessingOps = async (nextOps) => {
    if (!originalImage) return;
    setSelectedPreprocessingOperations(nextOps);

    if (!hasAnyOperationSelected(nextOps)) {
      try {
        setProcessingStatus({ state: 'loading', message: t('preprocessing_loading') });
        const res = await api.post(`/api/images/${originalImage.id}/process`, { reset: true });
        const updated = { ...res.data, _timestamp: Date.now() };
        setProcessedImage(null);
        setProcessingStatus({ state: 'idle', message: '' });
        setImages((prev) => prev.map((img) => (img.id === originalImage.id ? updated : img)));
      } catch (err) {
        const msg = err.response?.data?.detail || t('opencv_preprocessing_error');
        setProcessingStatus({ state: 'error', message: msg });
        toast.error(msg);
      }
      return;
    }

    try {
      setProcessingStatus({ state: 'loading', message: t('preprocessing_loading') });
      const res = await api.post(`/api/images/${originalImage.id}/process`, {
        flip_horizontal: nextOps.flip_horizontal,
        flip_vertical: nextOps.flip_vertical,
        rotate_90_steps: nextOps.rotate_90_steps,
        brightness: nextOps.brightness,
        background_removal: nextOps.background_removal,
        apply_clahe: nextOps.color_correction,
        reset: false,
      });
      const updated = { ...res.data, _timestamp: Date.now() };
      setProcessedImage(updated);
      setActivePreview('processed');
      setProcessingStatus({ state: 'success', message: t('opencv_preprocessing_success') });
      setImages((prev) => prev.map((img) => (img.id === originalImage.id ? updated : img)));
    } catch (err) {
      const msg = err.response?.data?.detail || t('opencv_preprocessing_error');
      setProcessingStatus({ state: 'error', message: msg });
      toast.error(msg);
    }
  };

  const handleResetPreprocessing = () => {
    applyPreprocessingOps({ ...DEFAULT_PREPROCESSING_OPS });
  };

  const handleAnalyzeSoil = async () => {
    if (!originalImage) {
      toast.error(t('select_image'));
      return;
    }
    const useProcessedVersion = analysisImage === 'processed';
    try {
      setAnalyzing(true);
      setClassificationError(null);
      const res = await api.post(`/api/images/${originalImage.id}/classify`, {
        use_processed: useProcessedVersion,
      });
      setClassificationResult(res.data);
      setShowTechnicalDetails(false);
      setImages((prev) =>
        prev.map((item) =>
          item.id === originalImage.id ? { ...item, latest_analysis: res.data } : item
        )
      );
      toast.success(`${t('predicted_soil')}: ${getSoilDisplayName(res.data)}`);
    } catch (err) {
      const msg = err.response?.data?.detail || t('error_occurred');
      setClassificationError(msg);
      toast.error(msg);
    } finally {
      setAnalyzing(false);
    }
  };

  const handleClassifyStoredImage = async (img) => {
    try {
      setGalleryClassifyingId(img.id);
      const res = await api.post(`/api/images/${img.id}/classify`, { use_processed: false });
      toast.success(`${img.original_filename}: ${getSoilDisplayName(res.data)}`);
      setImages((prev) =>
        prev.map((item) => (item.id === img.id ? { ...item, latest_analysis: res.data } : item))
      );
      if (viewingImage && viewingImage.id === img.id) {
        setViewingImage((prev) => ({ ...prev, latest_analysis: res.data }));
      }
    } catch (err) {
      toast.error(err.response?.data?.detail || t('err_classify_stored'));
    } finally {
      setGalleryClassifyingId(null);
    }
  };

  const handleGalleryProcessImage = async (id) => {
    try {
      setGalleryProcessingId(id);
      const res = await api.post(`/api/images/${id}/process`);
      const updated = { ...res.data, _timestamp: Date.now() };
      setImages((prev) => prev.map((img) => (img.id === id ? updated : img)));
      if (viewingImage && viewingImage.id === id) {
        setViewingImage(updated);
      }
      toast.success(t('opencv_preprocessing_success'));
    } catch (err) {
      toast.error(err.response?.data?.detail || t('opencv_preprocessing_error'));
    } finally {
      setGalleryProcessingId(null);
    }
  };

  const handleDownloadProcessedImage = async (img) => {
    if (!img) return;
    try {
      setDownloadingProcessed(true);
      const res = await api.get(`/api/images/${img.id}/processed`, { responseType: 'blob' });
      const blobUrl = URL.createObjectURL(res.data);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = `processed_${img.original_filename || `soil_${img.id}.jpg`}`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(blobUrl);
    } catch (err) {
      toast.error(err.response?.data?.detail || t('opencv_preprocessing_error'));
    } finally {
      setDownloadingProcessed(false);
    }
  };

  const handleDeleteImage = async (id) => {
    if (!window.confirm(t('confirm_delete'))) return;
    try {
      await api.delete(`/api/images/${id}`);
      toast.success(t('image_deleted'));
      setImages((prev) => prev.filter((img) => img.id !== id));
      if (viewingImage && viewingImage.id === id) setViewingImage(null);
      if (originalImage && originalImage.id === id) handleReplaceImage();
    } catch (err) {
      toast.error(err.response?.data?.detail || t('err_delete_image'));
    }
  };

  const getImagePath = (imgId, isProcessed = false, ts) => {
    const endpoint = isProcessed ? 'processed' : 'file';
    return `/api/images/${imgId}/${endpoint}${ts ? `?ts=${ts}` : ''}`;
  };

  const getFarmDisplayName = (farmId) => {
    if (!farmId) return t('no_farm_selected');
    const f = farms.find((farm) => farm.id === farmId);
    if (!f) return `${t('farm_item_prefix')} #${farmId}`;
    return f.farm_name + (f.field_name ? ` (${f.field_name})` : '');
  };

  const getSoilDisplayName = (analysis) => {
    if (!analysis) return '';
    const langKey = `name_${language}`;
    if (analysis.soil_info?.[langKey]) return analysis.soil_info[langKey];
    if (language === 'gu' && analysis.soil_info?.name_gu) return analysis.soil_info.name_gu;
    if (analysis.predicted_soil_type) {
      const soilKey = analysis.predicted_soil_type.toLowerCase();
      const translated = t(soilKey);
      if (translated && translated !== soilKey) return translated;
    }
    return analysis.predicted_soil_name || analysis.predicted_soil_type?.replace('_', ' ');
  };

  const filteredGalleryImages = galleryFilterFarm
    ? images.filter((img) => String(img.farm_id) === String(galleryFilterFarm))
    : images;

  const renderFarmerAnalysis = (analysis, matchedSoilTest, imageMeta = null) => {
    if (!analysis) return null;

    const resolvedImageId = imageMeta?.id || analysis.soil_image_id || originalImage?.id || null;
    const resolvedFarmId =
      imageMeta?.farm_id ||
      originalImage?.farm_id ||
      (selectedFarmId ? Number(selectedFarmId) : null);
    const resolvedUseProcessed = imageMeta
      ? analysis.image_version_used === 'processed'
      : analysis.image_version_used
      ? analysis.image_version_used === 'processed'
      : analysisImage === 'processed';

    return (
      <div className="agrinex-result-panel">
        <div className="agrinex-result-top">
          <div>
            <span className="agrinex-soil-eyebrow">{t('predicted_soil')}</span>
            <h3 className="agrinex-soil-heading">{getSoilDisplayName(analysis)}</h3>
          </div>
          {analysis.image_version_used && (
            <span className="agrinex-version-pill">
              {analysis.image_version_used === 'processed'
                ? t('analyzing_version_processed')
                : t('analyzing_version_original')}
            </span>
          )}
        </div>

        {analysis.soil_info && (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))',
              gap: 12,
              marginTop: 12,
            }}
          >
            <div className="agrinex-info-box" style={{ margin: 0 }}>
              <strong>{t('characteristics')}</strong>
              <p>{analysis.soil_info.characteristics}</p>
            </div>
            <div className="agrinex-info-box" style={{ margin: 0 }}>
              <strong>{t('suitable_crops')}</strong>
              <p>{analysis.soil_info.typical_crops}</p>
            </div>
          </div>
        )}

        <div style={{ marginTop: 14 }}>
          <SoilImprovementSection
            soilType={analysis.predicted_soil_type || analysis.predicted_soil}
            soilTest={matchedSoilTest}
          />
        </div>

        {(analysis.confidence_warning || analysis.quality_warning) && (
          <div className="agrinex-notice warning">
            <AlertCircle size={17} />
            <div>
              <strong>{t('quality_reliability_notice')}: </strong>
              <span>{analysis.confidence_warning || analysis.quality_warning}</span>
            </div>
          </div>
        )}

        <AiModelInsights
          soilImageId={resolvedImageId}
          useProcessed={resolvedUseProcessed}
          soilTestId={matchedSoilTest?.id || null}
          farmId={resolvedFarmId}
        />

        <div style={{ marginTop: 14 }}>
          <button
            type="button"
            className="agrinex-collapsible-toggle"
            onClick={() => setShowTechnicalDetails((prev) => !prev)}
            aria-expanded={showTechnicalDetails}
          >
            <span>
              {showTechnicalDetails ? t('hide_technical_details') : t('view_technical_details')}
            </span>
            {showTechnicalDetails ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>

          {showTechnicalDetails && (
            <div
              style={{
                marginTop: 10,
                padding: 14,
                borderRadius: 10,
                border: '1px solid var(--border-color)',
                background: '#ffffff',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  flexWrap: 'wrap',
                  gap: 8,
                  marginBottom: 10,
                }}
              >
                <span className="ai-model-tag">{analysis.model_name || t('ai_model_name')}</span>
                <span className="ai-confidence-pill high">
                  {analysis.confidence}% {t('confidence')}
                </span>
              </div>
              {analysis.probabilities && (
                <div className="ai-probabilities-list">
                  <div className="agrinex-sublabel">{t('probability_breakdown')}</div>
                  {Object.entries(analysis.probabilities).map(([clsName, probVal]) => {
                    const isWinner =
                      clsName === analysis.predicted_soil_type ||
                      clsName === analysis.predicted_soil;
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
                        <span className={`prob-value ${isWinner ? 'highlight' : ''}`}>
                          {probVal}%
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
              <div className="agrinex-notice info" style={{ marginTop: 10 }}>
                <Info size={16} />
                <div>
                  <strong>{t('ml_disclaimer_title')}: </strong>
                  <span>{analysis.disclaimer}</span>
                </div>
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
      {/* 1. Simple Farmer-First Page Heading */}
      <div className="agrinex-hero-header">
        <div>
          <h1 className="agrinex-hero-title">{t('analyze_your_soil')}</h1>
          <p className="agrinex-hero-subtitle">{t('analyze_soil_short_desc')}</p>
        </div>
      </div>

      {/* 2. Farm & Soil Test Selection + Side-by-Side Upload & Preprocessing Workspace */}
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
                  {farm.farm_name} {farm.field_name ? `(${farm.field_name})` : ''} —{' '}
                  {farm.location || t('field_fallback')}
                </option>
              ))}
            </select>
            {farms.length === 0 && <small className="agrinex-hint-warn">{t('no_farms')}</small>}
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
                  {t('test_item_prefix')} #{st.id} ({new Date(st.tested_at).toLocaleDateString()}) • pH {st.ph}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Side-by-Side 2-Column Workspace */}
        <div className="agrinex-workspace-split">
          {/* LEFT COLUMN — Upload Soil Image */}
          <div className="agrinex-split-col">
            <div className="agrinex-split-col-head">
              <h2>
                <Upload size={18} /> {t('upload_soil_image_col')}
              </h2>
              {originalImage && (
                <button
                  type="button"
                  className="secondary-btn inline-btn"
                  onClick={handleReplaceImage}
                  disabled={uploading || analyzing}
                >
                  <RefreshCw size={13} /> {t('replace_image')}
                </button>
              )}
            </div>

            {!originalImage ? (
              <>
                <div className="agrinex-mode-pills">
                  <button
                    type="button"
                    className={`agrinex-pill-btn ${uploadMode === 'file' ? 'active' : ''}`}
                    onClick={() => setUploadMode('file')}
                  >
                    <Upload size={15} /> {t('file_upload')}
                  </button>
                  <button
                    type="button"
                    className={`agrinex-pill-btn ${uploadMode === 'camera' ? 'active' : ''}`}
                    onClick={() => setUploadMode('camera')}
                  >
                    <Camera size={15} /> {t('live_camera')}
                  </button>
                </div>

                {uploadMode === 'camera' ? (
                  <CameraCapture
                    onPhotoSelected={(capturedFile) => {
                      setUploadMode('file');
                      uploadSoilFile(capturedFile);
                    }}
                    onClose={() => setUploadMode('file')}
                  />
                ) : (
                  <div
                    className={`agrinex-dropzone ${isDragging ? 'dragging' : ''}`}
                    onDrop={handleDrop}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setIsDragging(true);
                    }}
                    onDragLeave={() => setIsDragging(false)}
                    onClick={() => !uploading && fileInputRef.current?.click()}
                  >
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                      onChange={(e) => {
                        if (e.target.files && e.target.files[0]) {
                          uploadSoilFile(e.target.files[0]);
                        }
                      }}
                      style={{ display: 'none' }}
                    />
                    {uploading ? (
                      <div className="agrinex-drop-prompt">
                        <div className="spinner"></div>
                        <p>{t('loading')}</p>
                      </div>
                    ) : (
                      <div className="agrinex-drop-prompt">
                        <div className="agrinex-drop-icon-circle">
                          <Upload size={24} />
                        </div>
                        <h4>{t('drag_drop')}</h4>
                        <p>{t('supported_formats')}</p>
                      </div>
                    )}
                  </div>
                )}
              </>
            ) : (
              <>
                <div className="agrinex-split-img-box">
                  <AuthenticatedImage
                    srcPath={getImagePath(originalImage.id, false, originalImage._timestamp)}
                    alt={originalImage.original_filename}
                    fallbackText={t('image_file_unavailable')}
                  />
                </div>
                <div className="agrinex-split-meta-bar">
                  <strong>{originalImage.original_filename}</strong>
                  <span>{(originalImage.file_size / 1024).toFixed(1)} KB</span>
                </div>
              </>
            )}
          </div>

          {/* RIGHT COLUMN — Enhance Your Image */}
          <div className="agrinex-split-col">
            <div className="agrinex-split-col-head">
              <h2>
                <Sparkles size={18} /> {t('enhance_your_image_col')}
              </h2>
              {processedImage && (
                <button
                  type="button"
                  className="secondary-btn inline-btn"
                  onClick={() =>
                    setActivePreview((prev) => (prev === 'processed' ? 'original' : 'processed'))
                  }
                >
                  <Eye size={13} />{' '}
                  {activePreview === 'processed' ? t('view_original') : t('return_to_enhanced')}
                </button>
              )}
            </div>

            {!originalImage ? (
              <div className="agrinex-split-img-box" style={{ color: '#64748b', textAlign: 'center' }}>
                <ImageIcon size={32} />
                <p style={{ margin: 0, fontSize: '0.88rem', maxWidth: 300 }}>
                  {t('upload_first_hint')}
                </p>
              </div>
            ) : (
              <>
                {/* Simple Preprocessing Controls */}
                <div className="agrinex-opencv-actions">
                  <button
                    type="button"
                    className={`agrinex-opencv-ctrl-btn ${
                      selectedPreprocessingOperations.color_correction ? 'active' : ''
                    }`}
                    onClick={() =>
                      applyPreprocessingOps({
                        ...selectedPreprocessingOperations,
                        color_correction: !selectedPreprocessingOperations.color_correction,
                      })
                    }
                    disabled={processingStatus.state === 'loading'}
                  >
                    <Sparkles size={14} /> {t('color_correction_label')}
                  </button>

                  <button
                    type="button"
                    className={`agrinex-opencv-ctrl-btn ${
                      selectedPreprocessingOperations.background_removal ? 'active' : ''
                    }`}
                    onClick={() =>
                      applyPreprocessingOps({
                        ...selectedPreprocessingOperations,
                        background_removal: !selectedPreprocessingOperations.background_removal,
                      })
                    }
                    disabled={processingStatus.state === 'loading'}
                  >
                    <Scissors size={14} /> {t('background_removal')}
                  </button>

                  <button
                    type="button"
                    className={`agrinex-opencv-ctrl-btn ${
                      selectedPreprocessingOperations.flip_horizontal ? 'active' : ''
                    }`}
                    onClick={() =>
                      applyPreprocessingOps({
                        ...selectedPreprocessingOperations,
                        flip_horizontal: !selectedPreprocessingOperations.flip_horizontal,
                      })
                    }
                    disabled={processingStatus.state === 'loading'}
                  >
                    <FlipHorizontal2 size={14} /> {t('flip_horizontal')}
                  </button>

                  <button
                    type="button"
                    className={`agrinex-opencv-ctrl-btn ${
                      selectedPreprocessingOperations.flip_vertical ? 'active' : ''
                    }`}
                    onClick={() =>
                      applyPreprocessingOps({
                        ...selectedPreprocessingOperations,
                        flip_vertical: !selectedPreprocessingOperations.flip_vertical,
                      })
                    }
                    disabled={processingStatus.state === 'loading'}
                  >
                    <FlipVertical2 size={14} /> {t('flip_vertical')}
                  </button>

                  <button
                    type="button"
                    className={`agrinex-opencv-ctrl-btn ${
                      selectedPreprocessingOperations.rotate_90_steps > 0 ? 'active' : ''
                    }`}
                    onClick={() =>
                      applyPreprocessingOps({
                        ...selectedPreprocessingOperations,
                        rotate_90_steps:
                          (selectedPreprocessingOperations.rotate_90_steps + 1) % 4,
                      })
                    }
                    disabled={processingStatus.state === 'loading'}
                  >
                    <RotateCw size={14} /> {t('rotate_90')}
                    {selectedPreprocessingOperations.rotate_90_steps > 0
                      ? ` (${selectedPreprocessingOperations.rotate_90_steps * 90}°)`
                      : ''}
                  </button>

                  <button
                    type="button"
                    className="agrinex-opencv-ctrl-btn"
                    onClick={handleResetPreprocessing}
                    disabled={
                      processingStatus.state === 'loading' ||
                      !hasAnyOperationSelected(selectedPreprocessingOperations)
                    }
                  >
                    <RotateCcw size={14} /> {t('reset_preprocessing')}
                  </button>
                </div>

                {/* Compact Brightness Slider */}
                <div className="agrinex-opencv-slider-row">
                  <Sun size={15} />
                  <label htmlFor="opencv_brightness_slider">{t('brightness')}</label>
                  <input
                    id="opencv_brightness_slider"
                    type="range"
                    min="-80"
                    max="80"
                    step="5"
                    value={selectedPreprocessingOperations.brightness}
                    onChange={(e) =>
                      setSelectedPreprocessingOperations((prev) => ({
                        ...prev,
                        brightness: Number(e.target.value),
                      }))
                    }
                    onMouseUp={(e) =>
                      applyPreprocessingOps({
                        ...selectedPreprocessingOperations,
                        brightness: Number(e.target.value),
                      })
                    }
                    onTouchEnd={(e) =>
                      applyPreprocessingOps({
                        ...selectedPreprocessingOperations,
                        brightness: Number(e.target.value),
                      })
                    }
                    disabled={processingStatus.state === 'loading'}
                  />
                  <span>
                    {selectedPreprocessingOperations.brightness > 0
                      ? `+${selectedPreprocessingOperations.brightness}`
                      : selectedPreprocessingOperations.brightness}
                  </span>
                </div>

                {/* Preview Box: Empty State / Loading / Processed or View Original */}
                <div className="agrinex-split-img-box">
                  {processingStatus.state === 'loading' ? (
                    <div style={{ textAlign: 'center', color: '#475569' }}>
                      <div className="spinner" style={{ margin: '0 auto 8px' }}></div>
                      <p style={{ margin: 0, fontSize: '0.88rem' }}>{processingStatus.message}</p>
                    </div>
                  ) : processedImage ? (
                    <AuthenticatedImage
                      srcPath={getImagePath(
                        processedImage.id,
                        activePreview === 'processed',
                        processedImage._timestamp
                      )}
                      alt={
                        activePreview === 'processed'
                          ? t('processed_image_output')
                          : t('original_uploaded_image')
                      }
                      fallbackText={t('image_file_unavailable')}
                    />
                  ) : (
                    <div style={{ textAlign: 'center', color: '#64748b', maxWidth: 300 }}>
                      <Sparkles size={26} style={{ marginBottom: 8, color: 'var(--primary)' }} />
                      <p style={{ margin: 0, fontSize: '0.86rem' }}>{t('enhance_empty_state')}</p>
                    </div>
                  )}
                </div>

                {/* Feedback + Download Processed Image */}
                {processingStatus.state === 'success' && (
                  <div className="agrinex-notice success" style={{ marginTop: 0 }}>
                    <CheckCircle2 size={16} />
                    <span>{processingStatus.message}</span>
                  </div>
                )}
                {processingStatus.state === 'error' && (
                  <div className="agrinex-notice error" style={{ marginTop: 0 }}>
                    <AlertCircle size={16} />
                    <span>{processingStatus.message}</span>
                  </div>
                )}

                {processedImage && (
                  <div className="agrinex-split-meta-bar">
                    <span>
                      {activePreview === 'processed'
                        ? t('processed_image_output')
                        : t('original_uploaded_image')}
                    </span>
                    <button
                      type="button"
                      className="secondary-btn inline-btn"
                      onClick={() => handleDownloadProcessedImage(processedImage)}
                      disabled={downloadingProcessed}
                    >
                      <Download size={14} /> {t('download_processed_image')}
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </div>

        {/* Bottom Action Bar — Analyze Selected Image Version */}
        {originalImage && (
          <div className="agrinex-analyze-bar">
            <span className="agrinex-version-pill">
              <CheckCircle2 size={15} />
              {analysisImage === 'processed'
                ? t('analyzing_version_processed')
                : t('analyzing_version_original')}
            </span>

            <button
              type="button"
              className="primary-btn agrinex-primary-cta"
              onClick={handleAnalyzeSoil}
              disabled={analyzing || processingStatus.state === 'loading'}
            >
              {analyzing ? (
                <>
                  <span className="btn-spinner"></span> {t('analyzing_soil')}
                </>
              ) : (
                <>
                  <Sparkles size={17} /> {t('analyze_soil_cta')}
                </>
              )}
            </button>
          </div>
        )}

        {classificationError && (
          <div className="agrinex-notice error" style={{ marginTop: 14 }}>
            <AlertCircle size={16} />
            <span>{classificationError}</span>
          </div>
        )}
      </section>

      {/* 3. Simplified Farmer Soil Analysis Result */}
      {classificationResult && renderFarmerAnalysis(classificationResult, activeSoilTest)}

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
              <option value="">
                {t('all_farms')} ({images.length})
              </option>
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
                    onClick={() => setViewingImage(img)}
                  >
                    {isUnavailable ? (
                      <div className="agrinex-thumb-missing" title={t('image_file_unavailable')}>
                        <ImageOff size={20} />
                      </div>
                    ) : (
                      <AuthenticatedImage
                        srcPath={getImagePath(img.id, false, img._timestamp)}
                        alt={img.original_filename}
                        fallbackText=""
                        onError={() =>
                          setBrokenImages((prev) => ({ ...prev, [`orig_${img.id}`]: true }))
                        }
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
                          {getSoilDisplayName(analysis)}
                        </span>
                      ) : (
                        <span className="agrinex-mini-pending-badge">{t('pending_analysis')}</span>
                      )}
                    </div>

                    <div className="agrinex-compact-meta">
                      <span>
                        <MapPin size={12} /> {getFarmDisplayName(img.farm_id)}
                      </span>
                      <span>
                        <Calendar size={12} /> {new Date(img.uploaded_at).toLocaleDateString()}
                      </span>
                      {(img.processed_available || img.processed_path) && (
                        <span className="agrinex-opencv-dot">{t('processed')}</span>
                      )}
                    </div>

                    <div className="agrinex-compact-actions">
                      <button
                        type="button"
                        className="agrinex-act-btn"
                        onClick={() => setViewingImage(img)}
                      >
                        <Eye size={13} /> {t('view_details')}
                      </button>
                      <button
                        type="button"
                        className="agrinex-act-btn"
                        onClick={() => handleClassifyStoredImage(img)}
                        disabled={galleryClassifyingId === img.id || img.file_available === false}
                        title={
                          img.file_available === false ? t('image_file_unavailable') : t('reanalyze')
                        }
                      >
                        <RefreshCw size={13} />{' '}
                        {galleryClassifyingId === img.id ? '...' : t('reanalyze')}
                      </button>
                      <button
                        type="button"
                        className="agrinex-act-btn"
                        onClick={() => handleGalleryProcessImage(img.id)}
                        disabled={galleryProcessingId === img.id || img.file_available === false}
                        title={
                          img.file_available === false
                            ? t('image_file_unavailable')
                            : t('process_image')
                        }
                      >
                        <Cpu size={13} />{' '}
                        {galleryProcessingId === img.id ? '...' : t('run_opencv')}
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

      {/* Detail Modal */}
      {viewingImage && (
        <div className="image-modal-backdrop" onClick={() => setViewingImage(null)}>
          <div
            className="image-modal-content"
            onClick={(e) => e.stopPropagation()}
            style={{ maxWidth: 940 }}
          >
            <div className="image-modal-header">
              <div>
                <h3>{viewingImage.original_filename}</h3>
                <small style={{ color: '#64748b' }}>
                  {getFarmDisplayName(viewingImage.farm_id)} •{' '}
                  {(viewingImage.file_size / 1024).toFixed(1)} KB
                </small>
              </div>
              <button
                className="modal-close-btn"
                onClick={() => setViewingImage(null)}
                aria-label={t('cancel')}
              >
                <X size={20} />
              </button>
            </div>

            <div className="modal-comparison-grid">
              <div className="modal-image-col">
                <div className="col-header">
                  <span className="badge-tag original-tag">{t('original')}</span>
                </div>
                <div className="modal-img-wrapper">
                  {viewingImage.file_available === false ||
                  brokenImages[`modal_orig_${viewingImage.id}`] ? (
                    <div className="modal-unprocessed-box" style={{ color: '#94a3b8' }}>
                      <ImageOff size={36} />
                      <p>{t('image_file_unavailable')}</p>
                    </div>
                  ) : (
                    <AuthenticatedImage
                      srcPath={getImagePath(viewingImage.id, false, viewingImage._timestamp)}
                      alt={t('original')}
                      fallbackText={t('image_file_unavailable')}
                      onError={() =>
                        setBrokenImages((prev) => ({
                          ...prev,
                          [`modal_orig_${viewingImage.id}`]: true,
                        }))
                      }
                    />
                  )}
                </div>
              </div>

              <div className="modal-image-col">
                <div className="col-header">
                  <span className="badge-tag processed-tag">{t('processed')}</span>
                </div>
                <div className="modal-img-wrapper">
                  {viewingImage.processed_available || viewingImage.processed_path ? (
                    viewingImage.processed_available === false ||
                    brokenImages[`modal_proc_${viewingImage.id}`] ? (
                      <div className="modal-unprocessed-box" style={{ color: '#94a3b8' }}>
                        <ImageOff size={36} />
                        <p>{t('image_file_unavailable')}</p>
                      </div>
                    ) : (
                      <AuthenticatedImage
                        srcPath={getImagePath(viewingImage.id, true, viewingImage._timestamp)}
                        alt={t('processed')}
                        fallbackText={t('image_file_unavailable')}
                        onError={() =>
                          setBrokenImages((prev) => ({
                            ...prev,
                            [`modal_proc_${viewingImage.id}`]: true,
                          }))
                        }
                      />
                    )
                  ) : (
                    <div className="modal-unprocessed-box">
                      <Cpu size={32} />
                      <button
                        className="primary-btn inline-btn"
                        onClick={() => handleGalleryProcessImage(viewingImage.id)}
                        disabled={
                          galleryProcessingId === viewingImage.id ||
                          viewingImage.file_available === false
                        }
                      >
                        {galleryProcessingId === viewingImage.id
                          ? t('loading')
                          : t('process_image')}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {viewingImage.latest_analysis ? (
              <div style={{ marginTop: 18 }}>
                {renderFarmerAnalysis(
                  viewingImage.latest_analysis,
                  String(viewingImage.farm_id) === String(selectedFarmId)
                    ? availableSoilTests.find(
                        (st) => String(st.id) === String(viewingImage.soil_test_id)
                      ) ||
                        availableSoilTests[0] ||
                        null
                    : null,
                  viewingImage
                )}
              </div>
            ) : (
              <div style={{ textAlign: 'center', marginTop: 16 }}>
                <button
                  type="button"
                  className="primary-btn inline-btn"
                  onClick={() => handleClassifyStoredImage(viewingImage)}
                  disabled={
                    galleryClassifyingId === viewingImage.id ||
                    viewingImage.file_available === false
                  }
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
