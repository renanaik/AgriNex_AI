import React from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  Sprout,
  RefreshCw,
} from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';

const CATEGORY_META = {
  'No major nutrient deficiency': {
    tone: 'healthy',
    i18nKey: 'nd_cat_none',
    descKey: 'nd_short_desc_none',
    Icon: CheckCircle2,
  },
  'Nitrogen deficiency': {
    tone: 'warning',
    i18nKey: 'nd_cat_nitrogen',
    descKey: 'nd_short_desc_nitrogen',
    Icon: AlertTriangle,
  },
  'Phosphorus deficiency': {
    tone: 'warning',
    i18nKey: 'nd_cat_phosphorus',
    descKey: 'nd_short_desc_phosphorus',
    Icon: AlertTriangle,
  },
  'Potassium deficiency': {
    tone: 'warning',
    i18nKey: 'nd_cat_potassium',
    descKey: 'nd_short_desc_potassium',
    Icon: AlertTriangle,
  },
  'Multiple nutrient deficiencies': {
    tone: 'danger',
    i18nKey: 'nd_cat_multiple',
    descKey: 'nd_short_desc_multiple',
    Icon: XCircle,
  },
};

function getIndicatorStatus(key, val, imputedFeatures = []) {
  if (imputedFeatures.includes(key) || val === null || val === undefined || val === '') {
    return { labelKey: 'nd_status_imputed', tone: 'neutral', displayVal: null };
  }
  const num = Number(val);
  if (key === 'nitrogen') {
    return num < 100
      ? { labelKey: 'nd_status_low', tone: 'danger', displayVal: `${num} mg/kg` }
      : { labelKey: 'nd_status_adequate', tone: 'healthy', displayVal: `${num} mg/kg` };
  }
  if (key === 'phosphorus') {
    return num < 25
      ? { labelKey: 'nd_status_low', tone: 'danger', displayVal: `${num} mg/kg` }
      : { labelKey: 'nd_status_adequate', tone: 'healthy', displayVal: `${num} mg/kg` };
  }
  if (key === 'potassium') {
    return num < 120
      ? { labelKey: 'nd_status_low', tone: 'danger', displayVal: `${num} mg/kg` }
      : { labelKey: 'nd_status_adequate', tone: 'healthy', displayVal: `${num} mg/kg` };
  }
  if (key === 'ph') {
    if (num < 5.5) return { labelKey: 'nd_status_acidic', tone: 'warning', displayVal: `${num}` };
    if (num > 8.2) return { labelKey: 'nd_status_alkaline', tone: 'warning', displayVal: `${num}` };
    return { labelKey: 'nd_status_optimal', tone: 'healthy', displayVal: `${num}` };
  }
  if (key === 'organic_matter') {
    return num < 1.5
      ? { labelKey: 'nd_status_low', tone: 'warning', displayVal: `${num}%` }
      : { labelKey: 'nd_status_adequate', tone: 'healthy', displayVal: `${num}%` };
  }
  if (key === 'moisture') {
    if (num < 15) return { labelKey: 'nd_status_low', tone: 'warning', displayVal: `${num}%` };
    if (num > 55) return { labelKey: 'nd_status_high', tone: 'warning', displayVal: `${num}%` };
    return { labelKey: 'nd_status_adequate', tone: 'healthy', displayVal: `${num}%` };
  }
  return { labelKey: 'nd_status_adequate', tone: 'neutral', displayVal: String(num) };
}

function NutrientDeficiencyCard({
  prediction,
  readings = {},
  timestamp = null,
  loading = false,
  error = null,
  isStale = false,
  showEmptyState = false,
  compactPlaceholder = null,
  onRerun = null,
}) {
  const { t } = useLanguage();

  if (loading) {
    return (
      <div className="nd-card nd-card-loading">
        <div className="spinner"></div>
        <p>{t('nd_predicting')}</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="nd-card nd-card-error" role="alert">
        <div className="nd-error-row">
          <AlertTriangle size={20} />
          <div>
            <strong>{t('nd_prediction_failed')}</strong>
            <p>{error}</p>
          </div>
        </div>
        {onRerun && (
          <button type="button" className="secondary-btn inline-btn" onClick={onRerun}>
            <RefreshCw size={14} /> {t('nd_try_again')}
          </button>
        )}
      </div>
    );
  }

  if (!prediction) {
    if (compactPlaceholder) {
      return (
        <div className="nd-card nd-card-placeholder">
          <Activity size={20} className="nd-placeholder-icon" />
          <p className="nd-placeholder-text">{compactPlaceholder}</p>
        </div>
      );
    }
    if (!showEmptyState) return null;
    return (
      <div className="nd-card nd-card-empty">
        <Activity size={28} className="nd-empty-icon" />
        <div>
          <h4>{t('nd_empty_title')}</h4>
          <p>{t('nd_empty_desc')}</p>
        </div>
      </div>
    );
  }

  const catInfo = CATEGORY_META[prediction.predicted_category] || {
    tone: 'warning',
    i18nKey: '',
    descKey: '',
    Icon: AlertTriangle,
  };
  const StatusIcon = catInfo.Icon;
  const imputed = prediction.imputed_features || [];

  const featureItems = [
    { key: 'nitrogen', label: t('nitrogen') },
    { key: 'phosphorus', label: t('phosphorus') },
    { key: 'potassium', label: t('potassium') },
    { key: 'ph', label: t('soil_ph') },
    { key: 'organic_matter', label: t('organic_matter') },
    { key: 'moisture', label: t('moisture') },
  ];

  const displayCategory = catInfo.i18nKey ? t(catInfo.i18nKey) : prediction.predicted_category;
  const shortExplanation = catInfo.descKey ? t(catInfo.descKey) : '';
  const displayTime = timestamp
    ? new Date(timestamp).toLocaleString()
    : new Date().toLocaleString();

  return (
    <div className={`nd-card nd-tone-${catInfo.tone}`}>
      <div className="nd-card-header">
        <div className="nd-title-wrap">
          <span className="nd-eyebrow">{t('nd_farmer_result_title')}</span>
          <div className="nd-category-row">
            <StatusIcon size={22} className={`nd-cat-icon ${catInfo.tone}`} />
            <h3 className="nd-category-heading">{displayCategory}</h3>
          </div>
          {shortExplanation && (
            <p style={{ margin: '6px 0 0', fontSize: '0.9rem', color: '#334155' }}>
              {shortExplanation}
            </p>
          )}
        </div>

        <div className="nd-meta-badges">
          <span className="nd-timestamp-badge">
            <Clock size={13} /> {displayTime}
          </span>
        </div>
      </div>

      {isStale && (
        <div className="nd-stale-banner">
          <AlertTriangle size={15} />
          <span>{t('nd_readings_changed_hint')}</span>
          {onRerun && (
            <button type="button" className="secondary-btn inline-btn" onClick={onRerun}>
              <RefreshCw size={13} /> {t('predict_nutrient_deficiency')}
            </button>
          )}
        </div>
      )}

      {/* Affected Nutrients & Threshold Flags */}
      {prediction.agronomic_threshold_flags && prediction.agronomic_threshold_flags.length > 0 && (
        <div className="nd-flags-row">
          <strong>{t('nd_threshold_flags')}:</strong>{' '}
          <span>{prediction.agronomic_threshold_flags.join(' • ')}</span>
        </div>
      )}

      {/* Individual Nutrient Readings */}
      <div className="nd-section">
        <h4 className="nd-subhead">{t('nd_readings_indicators')}</h4>
        <div className="nd-indicators-grid">
          {featureItems.map((item) => {
            const st = getIndicatorStatus(item.key, readings[item.key], imputed);
            return (
              <div key={item.key} className={`nd-indicator-chip ${st.tone}`}>
                <span className="nd-ind-label">{item.label}</span>
                <strong className="nd-ind-val">
                  {st.displayVal !== null ? st.displayVal : t('nd_imputed_value')}
                </strong>
                <span className={`nd-ind-status ${st.tone}`}>{t(st.labelKey)}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Recommended Correction Actions */}
      {prediction.recommended_actions && prediction.recommended_actions.length > 0 && (
        <div className="nd-section">
          <h4 className="nd-subhead">
            <Sprout size={15} /> {t('nd_recommended_actions')}
          </h4>
          <ul className="nd-actions-list">
            {prediction.recommended_actions.map((act, idx) => (
              <li key={idx}>{act}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

export default NutrientDeficiencyCard;
