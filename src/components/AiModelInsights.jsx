import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  Camera,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Eye,
  Image as ImageIcon,
  Info,
  Layers,
  ShieldAlert,
  Sparkles,
  TestTube,
} from 'lucide-react';
import api from '../api/axios';
import { useLanguage } from '../context/useLanguage';
import AuthenticatedImage from './AuthenticatedImage';

const NUTRIENT_CATEGORY_KEYS = {
  'No major nutrient deficiency': 'nd_cat_none',
  'Nitrogen deficiency': 'nd_cat_nitrogen',
  'Phosphorus deficiency': 'nd_cat_phosphorus',
  'Potassium deficiency': 'nd_cat_potassium',
  'Multiple nutrient deficiencies': 'nd_cat_multiple',
};

const FEATURE_I18N_KEYS = {
  nitrogen: 'nitrogen',
  phosphorus: 'phosphorus',
  potassium: 'potassium',
  ph: 'soil_ph',
  organic_matter: 'organic_matter',
  moisture: 'moisture',
};

function getHealthTierClass(tier) {
  const normalized = (tier || '').toLowerCase();
  if (normalized === 'healthy') return 'tier-healthy';
  if (normalized === 'critical') return 'tier-critical';
  return 'tier-attention';
}

function formatModalityLabel(mode, t) {
  if (mode === 'hybrid') return t('ai_insights_mode_hybrid');
  if (mode === 'image_only') return t('ai_insights_mode_image');
  return t('ai_insights_mode_test');
}

function AiModelInsights({
  soilImageId = null,
  soilTestId = null,
  farmId = null,
  useProcessed = false,
  readings = null,
  farmImages = null,
}) {
  const { t, language } = useLanguage();

  const [fetchedFarmImages, setFetchedFarmImages] = useState([]);
  const [selectedFarmImageId, setSelectedFarmImageId] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showTechDetails, setShowTechDetails] = useState(false);

  // Reset user image override whenever parent input entity changes
  useEffect(() => {
    Promise.resolve().then(() => {
      setSelectedFarmImageId('');
    });
  }, [soilImageId, soilTestId, farmId]);

  // Optionally list farm photos when parent did not specify a soilImageId
  useEffect(() => {
    if (soilImageId || !farmId || Array.isArray(farmImages)) {
      Promise.resolve().then(() => setFetchedFarmImages([]));
      return undefined;
    }

    let active = true;
    api
      .get(`/api/farms/${farmId}/images`)
      .then((res) => {
        if (!active) return;
        setFetchedFarmImages(Array.isArray(res.data) ? res.data : []);
      })
      .catch(() => {
        if (active) setFetchedFarmImages([]);
      });

    return () => {
      active = false;
    };
  }, [soilImageId, farmId, farmImages]);

  const availableFarmImages = useMemo(() => {
    if (Array.isArray(farmImages)) return farmImages;
    return fetchedFarmImages;
  }, [farmImages, fetchedFarmImages]);

  const activeImageId = useMemo(() => {
    if (soilImageId) return Number(soilImageId);
    if (selectedFarmImageId) return Number(selectedFarmImageId);
    return null;
  }, [soilImageId, selectedFarmImageId]);

  const normalizedInlineReadings = useMemo(() => {
    if (soilTestId || !readings || typeof readings !== 'object') return null;
    const keys = ['nitrogen', 'phosphorus', 'potassium', 'ph', 'organic_matter', 'moisture'];
    const payload = {};
    let hasAny = false;
    keys.forEach((key) => {
      const val = readings[key];
      if (val !== null && val !== undefined && val !== '' && Number.isFinite(Number(val))) {
        payload[key] = Number(val);
        hasAny = true;
      }
    });
    return hasAny ? payload : null;
  }, [soilTestId, readings]);

  const readingsKey = useMemo(
    () => (normalizedInlineReadings ? JSON.stringify(normalizedInlineReadings) : ''),
    [normalizedInlineReadings]
  );

  useEffect(() => {
    if (!activeImageId && !soilTestId && !normalizedInlineReadings) {
      Promise.resolve().then(() => {
        setData(null);
        setError(null);
      });
      return undefined;
    }

    let cancelled = false;
    Promise.resolve().then(() => {
      if (!cancelled) {
        setLoading(true);
        setError(null);
      }
    });

    const requestBody = {
      farm_id: farmId ? Number(farmId) : null,
      soil_image_id: activeImageId,
      use_processed: Boolean(soilImageId ? useProcessed : false),
      soil_test_id: soilTestId ? Number(soilTestId) : null,
      inline_soil_test: !soilTestId ? normalizedInlineReadings : null,
      include_explainability: true,
    };

    api
      .post('/api/fusion/predict', requestBody)
      .then((res) => {
        if (!cancelled) {
          setData(res.data);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.response?.data?.detail || t('ai_insights_error'));
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [activeImageId, soilImageId, useProcessed, soilTestId, farmId, readingsKey, normalizedInlineReadings, t]);

  if (!activeImageId && !soilTestId && !normalizedInlineReadings) {
    return null;
  }

  const getLocalizedFeatureName = (featureKey, fallbackLabel) => {
    const key = FEATURE_I18N_KEYS[featureKey];
    return key ? t(key) : fallbackLabel || featureKey;
  };

  const getLocalizedNutrientCategory = (cat) => {
    if (!cat) return '';
    const key = NUTRIENT_CATEGORY_KEYS[cat];
    return key ? t(key) : cat;
  };

  const getLocalizedSoilTitle = (payload) => {
    if (!payload) return '';
    const langKey = `name_${language}`;
    if (payload.soil_info?.[langKey]) {
      return payload.soil_info[langKey];
    }
    if (language === 'gu' && payload.soil_info?.name_gu) {
      return payload.soil_info.name_gu;
    }
    return payload.predicted_soil_name || payload.predicted_soil_type?.replace('_', ' ') || '';
  };

  const getLocalizedHealthTier = (tier) => {
    const map = {
      Healthy: 'healthy',
      Moderate: 'moderate',
      'Needs Attention': 'needs_attention',
      Critical: 'critical',
      Poor: 'poor',
      'Visual Screening Only': 'visual_screening_only',
    };
    const key = map[tier];
    return key ? t(key) : tier || t('ai_attention_tier');
  };

  const getOriginalImagePath = (imgId, imageVersionUsed) => {
    const endpoint = imageVersionUsed === 'processed' ? 'processed' : 'file';
    return `/api/images/${imgId}/${endpoint}`;
  };

  const gradcam = data?.gradcam || null;
  const shap = data?.shap_explanation || null;
  const fused = data?.fused_assessment || null;
  const weights = fused?.modality_contributions || null;

  const shapContributions = shap?.feature_contributions || [];
  const maxAbsShap = Math.max(
    1,
    ...shapContributions.map((item) => Math.abs(item.shap_pct_points || 0))
  );

  return (
    <section className="ai-insights-section" aria-label={t('ai_insights_title')}>
      {/* Header */}
      <div className="ai-insights-header">
        <div>
          <h3 className="ai-insights-title">
            <Sparkles size={19} />
            <span>{t('ai_insights_title')}</span>
          </h3>
          <p className="ai-insights-subtitle">{t('ai_insights_subtitle')}</p>
        </div>

        <div className="ai-insights-header-meta">
          {data?.mode && (
            <span className={`ai-mode-pill mode-${data.mode}`}>
              {formatModalityLabel(data.mode, t)}
            </span>
          )}
        </div>
      </div>

      {/* Optional photo picker when report/advisory lacks a pre-linked soil image */}
      {!soilImageId && availableFarmImages.length > 0 && (
        <div className="ai-insights-photo-linker no-print">
          <label htmlFor="ai-insights-photo-select">
            <Camera size={15} />
            <span>{t('ai_insights_link_farm_photo')}</span>
          </label>
          <select
            id="ai-insights-photo-select"
            className="form-control"
            value={selectedFarmImageId}
            onChange={(e) => setSelectedFarmImageId(e.target.value)}
          >
            <option value="">{t('ai_insights_no_photo_option')}</option>
            {availableFarmImages.map((img) => (
              <option key={img.id} value={img.id}>
                #{img.id} — {img.original_filename || `Photo #${img.id}`}
                {img.latest_analysis?.predicted_soil_name
                  ? ` (${img.latest_analysis.predicted_soil_name})`
                  : ''}
              </option>
            ))}
          </select>
        </div>
      )}

      {loading && (
        <div className="ai-insights-loading">
          <div className="spinner"></div>
          <span>{t('ai_insights_loading')}</span>
        </div>
      )}

      {!loading && error && (
        <div className="ai-insights-error" role="alert">
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      )}

      {!loading && !error && data && (
        <>
          {/* 1. Hybrid Assessment Summary */}
          <div className="ai-insights-card">
            <div className="ai-card-head">
              <Layers size={18} />
              <h4>{t('ai_insights_hybrid_title')}</h4>
            </div>

            <div className="ai-insights-hybrid-grid">
              {/* Image Model Result */}
              <div className={`ai-modality-tile ${data.predicted_soil_name ? 'active' : 'muted'}`}>
                <span className="ai-tile-label">
                  <ImageIcon size={14} /> {t('ai_insights_image_soil_type')}
                </span>
                {data.predicted_soil_name ? (
                  <>
                    <div className="ai-tile-value">{getLocalizedSoilTitle(data)}</div>
                    <div className="ai-tile-sub">
                      {data.image_confidence}% {t('confidence')}
                    </div>
                  </>
                ) : (
                  <div className="ai-tile-empty">{t('ai_insights_not_available_image')}</div>
                )}
              </div>

              {/* Structured Data Model Result */}
              <div
                className={`ai-modality-tile ${
                  data.predicted_nutrient_category ? 'active' : 'muted'
                }`}
              >
                <span className="ai-tile-label">
                  <TestTube size={14} /> {t('ai_insights_nutrient_pred')}
                </span>
                {data.predicted_nutrient_category ? (
                  <>
                    <div className="ai-tile-value">
                      {getLocalizedNutrientCategory(data.predicted_nutrient_category)}
                    </div>
                    <div className="ai-tile-sub">
                      {data.nutrient_confidence}% {t('confidence')}
                    </div>
                  </>
                ) : (
                  <div className="ai-tile-empty">{t('ai_insights_not_available_test')}</div>
                )}
              </div>

              {/* Combined / Fused Health Tier */}
              <div
                className={`ai-modality-tile combined ${getHealthTierClass(
                  fused?.overall_health_tier
                )}`}
              >
                <span className="ai-tile-label">
                  <CheckCircle2 size={14} /> {t('ai_insights_combined_assessment')}
                </span>
                <div className="ai-tile-value">{getLocalizedHealthTier(fused?.overall_health_tier)}</div>
                <p className="ai-tile-summary">{fused?.summary}</p>
              </div>
            </div>

            {fused?.cross_modal_findings && fused.cross_modal_findings.length > 0 && (
              <ul className="ai-findings-list">
                {fused.cross_modal_findings.map((finding, idx) => (
                  <li key={idx}>{finding}</li>
                ))}
              </ul>
            )}
          </div>

          {/* 2 & 3. Visual & Structured Explainability Side-by-Side Grid */}
          <div className="ai-insights-xai-grid">
            {/* Image Explainability (Grad-CAM) */}
            <div className="ai-insights-card">
              <div className="ai-card-head">
                <Eye size={18} />
                <h4>{t('ai_insights_gradcam_title')}</h4>
              </div>

              {gradcam ? (
                <>
                  <div className="ai-gradcam-pair">
                    <figure className="ai-gradcam-frame">
                      <AuthenticatedImage
                        srcPath={getOriginalImagePath(gradcam.soil_image_id, gradcam.image_version_used)}
                        alt={t('ai_insights_original_img')}
                        className="ai-img-auth"
                        fallbackText={t('image_file_unavailable')}
                      />
                      <figcaption>{t('ai_insights_original_img')}</figcaption>
                    </figure>

                    <figure className="ai-gradcam-frame">
                      <img
                        src={gradcam.overlay_image_base64}
                        alt={t('ai_insights_gradcam_img')}
                      />
                      <figcaption>{t('ai_insights_gradcam_img')}</figcaption>
                    </figure>
                  </div>

                  <p className="ai-xai-caption">{t('ai_insights_gradcam_desc')}</p>
                  <div className="ai-gradcam-focus-chip">
                    <strong>{t('ai_insights_gradcam_focus')}:</strong> {gradcam.hotspot_region} (
                    {gradcam.high_activation_area_pct}%)
                  </div>
                </>
              ) : (
                <div className="ai-xai-empty">
                  <ImageIcon size={24} />
                  <p>{t('ai_insights_gradcam_unavailable')}</p>
                </div>
              )}
            </div>

            {/* Structured Data Explainability (SHAP) */}
            <div className="ai-insights-card">
              <div className="ai-card-head">
                <BarChart3 size={18} />
                <h4>{t('ai_insights_shap_title')}</h4>
              </div>

              {shap ? (
                <>
                  <p className="ai-xai-caption" style={{ marginTop: 0 }}>
                    {t('ai_insights_shap_params_label')}
                  </p>

                  <div className="shap-bars-list">
                    {shapContributions.map((fc) => {
                      const pctPts = Number(fc.shap_pct_points || 0);
                      const isPositive = pctPts >= 0;
                      const barWidth = Math.min(100, (Math.abs(pctPts) / maxAbsShap) * 100);
                      const valDisplay =
                        fc.value !== null && fc.value !== undefined
                          ? `${fc.value}${fc.unit ? ' ' + fc.unit : ''}`
                          : `~${fc.effective_value}${fc.unit ? ' ' + fc.unit : ''} (${t(
                              'nd_status_imputed'
                            )})`;

                      return (
                        <div key={fc.feature} className="shap-bar-row">
                          <div className="shap-param-meta">
                            <span className="shap-param-name">
                              {getLocalizedFeatureName(fc.feature, fc.label)}
                            </span>
                            <span className="shap-param-val">{valDisplay}</span>
                          </div>

                          <div
                            className="shap-diverging-track"
                            aria-label={`${getLocalizedFeatureName(fc.feature, fc.label)}: ${
                              pctPts >= 0 ? '+' : ''
                            }${pctPts}%`}
                          >
                            <div className="shap-half neg">
                              {!isPositive && (
                                <div
                                  className="shap-fill neg"
                                  style={{ width: `${Math.max(4, barWidth)}%` }}
                                />
                              )}
                            </div>
                            <span className="shap-zero-axis" />
                            <div className="shap-half pos">
                              {isPositive && (
                                <div
                                  className="shap-fill pos"
                                  style={{ width: `${Math.max(4, barWidth)}%` }}
                                />
                              )}
                            </div>
                          </div>

                          <span className={`shap-score ${isPositive ? 'pos' : 'neg'}`}>
                            {pctPts >= 0 ? '+' : ''}
                            {pctPts.toFixed(1)}%
                          </span>
                        </div>
                      );
                    })}
                  </div>

                  <div className="shap-legend-row">
                    <span className="shap-legend-item pos">
                      <span className="shap-dot pos" /> {t('ai_insights_shap_pos')}
                    </span>
                    <span className="shap-legend-item neg">
                      <span className="shap-dot neg" /> {t('ai_insights_shap_neg')}
                    </span>
                  </div>

                  <div className="shap-strongest-box">
                    <div className="shap-strongest-title">
                      {t('ai_insights_shap_strongest_title')}
                    </div>
                    <p>{shap.explanation_summary}</p>
                    <div className="shap-chips-row">
                      {(shap.top_positive_features || []).map((feat) => (
                        <span key={`pos-${feat}`} className="shap-chip pos">
                          + {getLocalizedFeatureName(feat, feat)}
                        </span>
                      ))}
                      {(shap.top_negative_features || []).map((feat) => (
                        <span key={`neg-${feat}`} className="shap-chip neg">
                          − {getLocalizedFeatureName(feat, feat)}
                        </span>
                      ))}
                    </div>
                  </div>
                </>
              ) : (
                <div className="ai-xai-empty">
                  <TestTube size={24} />
                  <p>{t('ai_insights_shap_unavailable')}</p>
                </div>
              )}
            </div>
          </div>

          {/* 4. Collapsible Technical Details & Model Limitations */}
          <div className="ai-tech-wrapper">
            <button
              type="button"
              className="agrinex-collapsible-toggle"
              onClick={() => setShowTechDetails((prev) => !prev)}
              aria-expanded={showTechDetails}
            >
              <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <Info size={16} />
                <span>
                  {showTechDetails
                    ? t('ai_insights_tech_toggle_hide')
                    : t('ai_insights_tech_toggle_show')}
                </span>
              </span>
              {showTechDetails ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>

            {showTechDetails && (
              <div className="ai-tech-panel">
                <div className="ai-tech-facts-grid">
                  <div>
                    <strong>{t('ai_insights_tech_fusion_strategy')}:</strong>{' '}
                    <span>{data.fusion_strategy}</span>
                  </div>
                  {weights && (
                    <div>
                      <strong>{t('ai_insights_tech_weights')}:</strong>{' '}
                      <span>
                        Image {Math.round((weights.image_weight || 0) * 100)}% / Soil Test{' '}
                        {Math.round((weights.structured_weight || 0) * 100)}%
                      </span>
                    </div>
                  )}
                  {gradcam && (
                    <div>
                      <strong>{t('ai_insights_tech_gradcam_layer')}:</strong>{' '}
                      <span>
                        {gradcam.target_layer} [{gradcam.feature_map_shape?.join('×')}]
                      </span>
                    </div>
                  )}
                  {shap && (
                    <div>
                      <strong>{t('ai_insights_tech_shap_method')}:</strong>{' '}
                      <span>
                        {shap.explainer_method} (Base {shap.base_value_pct}%, Δ{' '}
                        {shap.additivity_delta})
                      </span>
                    </div>
                  )}
                </div>

                {weights?.explanation && <p className="ai-tech-note">{weights.explanation}</p>}

                {shap?.chart_image_base64 && (
                  <div className="ai-shap-chart-box">
                    <div className="ai-shap-chart-label">{t('ai_insights_tech_shap_chart')}</div>
                    <img
                      src={shap.chart_image_base64}
                      alt={t('ai_insights_tech_shap_chart')}
                    />
                  </div>
                )}

                <div className="ai-disclaimers-stack">
                  <div className="ai-disclaimer-item">
                    <Info size={15} />
                    <div>
                      <strong>{t('ai_insights_causal_note_title')}: </strong>
                      <span>{shap?.causal_disclaimer || t('ai_insights_causal_note_body')}</span>
                    </div>
                  </div>
                  <div className="ai-disclaimer-item warning">
                    <ShieldAlert size={15} />
                    <div>
                      <strong>{t('ai_insights_validation_note_title')}: </strong>
                      <span>
                        {fused?.scientific_validation_note || t('ai_insights_validation_note_body')}
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}

export default AiModelInsights;
