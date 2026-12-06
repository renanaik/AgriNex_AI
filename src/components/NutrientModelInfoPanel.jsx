import React, { useState, useEffect } from 'react';
import { Cpu, ChevronDown, ChevronUp, AlertCircle } from 'lucide-react';
import { useLanguage } from '../context/LanguageContext';
import api from '../api/axios';

function NutrientModelInfoPanel() {
  const { t } = useLanguage();
  const [expanded, setExpanded] = useState(false);
  const [info, setInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let mounted = true;
    api
      .get('/api/soil-tests/deficiency-model-info')
      .then((res) => {
        if (mounted) setInfo(res.data);
      })
      .catch((err) => {
        if (mounted) {
          setError(err.response?.data?.detail || t('nd_model_info_unavailable'));
        }
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, [t]);

  const ev = info?.evaluation;
  const ds = info?.dataset;

  return (
    <div className="nd-model-info-panel">
      <button
        type="button"
        className="nd-model-info-toggle"
        onClick={() => setExpanded((prev) => !prev)}
        aria-expanded={expanded}
      >
        <div className="nd-model-info-title">
          <Cpu size={17} />
          <span>{t('nd_about_model_title')}</span>
        </div>
        {expanded ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
      </button>

      {expanded && (
        <div className="nd-model-info-body">
          {loading ? (
            <p className="hint-text">{t('loading')}</p>
          ) : error ? (
            <div className="nd-error-row">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
          ) : info ? (
            <>
              <div className="nd-benchmark-warning">
                <AlertCircle size={16} />
                <div>
                  <strong>{t('nd_synthetic_benchmark_notice_title')}:</strong>{' '}
                  <span>{t('nd_synthetic_benchmark_notice_body')}</span>
                </div>
              </div>

              <div className="nd-info-grid">
                <div className="nd-info-item">
                  <span className="nd-info-k">{t('nd_algorithm_label')}</span>
                  <strong>GradientBoostingClassifier (scikit-learn)</strong>
                  <small>Version: {info.model_version} • Status: {t('nd_model_active')}</small>
                </div>
                <div className="nd-info-item">
                  <span className="nd-info-k">{t('nd_benchmark_metrics_label')}</span>
                  <strong>
                    {(ev.accuracy * 100).toFixed(2)}% ({t('nd_synthetic_eval_tag')})
                  </strong>
                  <small>
                    Macro F1: {ev.macro_f1} • Train/Test: {ds.train_samples}/{ds.test_samples}
                  </small>
                </div>
              </div>

              <div className="nd-info-lists">
                <div>
                  <strong>{t('nd_input_features_label')} (6):</strong>
                  <p>
                    Nitrogen (mg/kg), Phosphorus (mg/kg), Potassium (mg/kg), Soil pH, Organic Matter
                    (%), Moisture (%)
                  </p>
                </div>
                <div>
                  <strong>{t('nd_prediction_categories_label')} (5):</strong>
                  <p>{(info.classes || []).join(' • ')}</p>
                </div>
                <div>
                  <strong>{t('nd_limitations_label')}:</strong>
                  <p>{info.limitations}</p>
                </div>
              </div>
            </>
          ) : null}
        </div>
      )}
    </div>
  );
}

export default NutrientModelInfoPanel;
