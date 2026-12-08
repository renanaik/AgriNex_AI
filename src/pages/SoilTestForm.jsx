import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  TestTube,
  TreePine,
  ArrowLeft,
  Cpu,
  ClipboardCheck,
  CheckCircle2,
  CircleDashed,
  Info,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useLanguage } from '../context/useLanguage';
import api from '../api/axios';
import NutrientDeficiencyCard from '../components/NutrientDeficiencyCard';

function SoilTestForm() {
  const { t } = useLanguage();
  const navigate = useNavigate();

  const [farms, setFarms] = useState([]);
  const [loadingFarms, setLoadingFarms] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [formData, setFormData] = useState({
    farm_id: '',
    nitrogen: '',
    phosphorus: '',
    potassium: '',
    ph: '',
    organic_matter: '',
    moisture: '',
    notes: '',
  });

  const [errors, setErrors] = useState({});
  const [predicting, setPredicting] = useState(false);
  const [predictionResult, setPredictionResult] = useState(null);
  const [predictionError, setPredictionError] = useState(null);
  const [predictionReadings, setPredictionReadings] = useState({});
  const [predictionTimestamp, setPredictionTimestamp] = useState(null);
  const [predictionStale, setPredictionStale] = useState(false);

  useEffect(() => {
    api
      .get('/api/farms')
      .then((res) => {
        if (Array.isArray(res.data)) {
          setFarms(res.data);
          if (res.data.length > 0) {
            setFormData((prev) => ({ ...prev, farm_id: res.data[0].id.toString() }));
          }
        }
      })
      .catch((err) => {
        console.error('Failed to load farms', err);
      })
      .finally(() => setLoadingFarms(false));
  }, []);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData((prev) => ({ ...prev, [name]: value }));
    // Clear field-specific error on change
    if (errors[name]) {
      setErrors((prev) => ({ ...prev, [name]: '' }));
    }
    if (
      predictionResult &&
      ['nitrogen', 'phosphorus', 'potassium', 'ph', 'organic_matter', 'moisture'].includes(name)
    ) {
      setPredictionStale(true);
    }
  };

  const validate = () => {
    const newErrors = {};

    // Nitrogen (0 - 500)
    if (formData.nitrogen === '') {
      newErrors.nitrogen = t('form_required');
    } else {
      const n = parseFloat(formData.nitrogen);
      if (isNaN(n) || n < 0 || n > 500) {
        newErrors.nitrogen = t('err_n_range');
      }
    }

    // Phosphorus (0 - 500)
    if (formData.phosphorus === '') {
      newErrors.phosphorus = t('form_required');
    } else {
      const p = parseFloat(formData.phosphorus);
      if (isNaN(p) || p < 0 || p > 500) {
        newErrors.phosphorus = t('err_p_range');
      }
    }

    // Potassium (0 - 500)
    if (formData.potassium === '') {
      newErrors.potassium = t('form_required');
    } else {
      const k = parseFloat(formData.potassium);
      if (isNaN(k) || k < 0 || k > 500) {
        newErrors.potassium = t('err_k_range');
      }
    }

    // Soil pH (0 - 14)
    if (formData.ph === '') {
      newErrors.ph = t('form_required');
    } else {
      const ph = parseFloat(formData.ph);
      if (isNaN(ph) || ph < 0 || ph > 14) {
        newErrors.ph = t('err_ph_range');
      }
    }

    // Organic Matter (0 - 100 optional)
    if (formData.organic_matter !== '') {
      const om = parseFloat(formData.organic_matter);
      if (isNaN(om) || om < 0 || om > 100) {
        newErrors.organic_matter = t('err_om_range');
      }
    }

    // Moisture (0 - 100 optional)
    if (formData.moisture !== '') {
      const m = parseFloat(formData.moisture);
      if (isNaN(m) || m < 0 || m > 100) {
        newErrors.moisture = t('err_moisture_range');
      }
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) {
      toast.error(t('err_fix_form'));
      return;
    }

    const payload = {
      farm_id: formData.farm_id ? parseInt(formData.farm_id, 10) : null,
      nitrogen: parseFloat(formData.nitrogen),
      phosphorus: parseFloat(formData.phosphorus),
      potassium: parseFloat(formData.potassium),
      ph: parseFloat(formData.ph),
      organic_matter: formData.organic_matter !== '' ? parseFloat(formData.organic_matter) : null,
      moisture: formData.moisture !== '' ? parseFloat(formData.moisture) : null,
      notes: formData.notes.trim() || null,
    };

    try {
      setSubmitting(true);
      await api.post('/api/soil-tests', payload);
      toast.success(t('soil_test_submitted'));
      navigate('/history');
    } catch (err) {
      const msg = err.response?.data?.detail || t('error_occurred');
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  };

  const validateForPrediction = () => {
    const newErrors = {};
    const fields = [
      { key: 'nitrogen', min: 0, max: 500, msg: t('err_n_range') },
      { key: 'phosphorus', min: 0, max: 500, msg: t('err_p_range') },
      { key: 'potassium', min: 0, max: 500, msg: t('err_k_range') },
      { key: 'ph', min: 0, max: 14, msg: t('err_ph_range') },
      { key: 'organic_matter', min: 0, max: 100, msg: t('err_om_range') },
      { key: 'moisture', min: 0, max: 100, msg: t('err_moisture_range') },
    ];
    let hasAtLeastOne = false;
    for (const f of fields) {
      const raw = formData[f.key];
      if (raw !== '' && raw !== null && raw !== undefined) {
        hasAtLeastOne = true;
        const num = parseFloat(raw);
        if (isNaN(num) || num < f.min || num > f.max) {
          newErrors[f.key] = f.msg;
        }
      }
    }
    if (!hasAtLeastOne) {
      newErrors.nitrogen = t('nd_enter_at_least_one');
    }
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handlePredictDeficiency = async () => {
    if (!validateForPrediction()) {
      const errMsg = t('nd_validation_error');
      setPredictionResult(null);
      setPredictionReadings({});
      setPredictionTimestamp(null);
      setPredictionStale(false);
      setPredictionError(errMsg);
      toast.error(errMsg);
      return;
    }

    const payload = {
      nitrogen: formData.nitrogen !== '' ? parseFloat(formData.nitrogen) : null,
      phosphorus: formData.phosphorus !== '' ? parseFloat(formData.phosphorus) : null,
      potassium: formData.potassium !== '' ? parseFloat(formData.potassium) : null,
      ph: formData.ph !== '' ? parseFloat(formData.ph) : null,
      organic_matter: formData.organic_matter !== '' ? parseFloat(formData.organic_matter) : null,
      moisture: formData.moisture !== '' ? parseFloat(formData.moisture) : null,
    };

    try {
      setPredicting(true);
      setPredictionError(null);
      setPredictionResult(null);
      setPredictionStale(false);
      const res = await api.post('/api/soil-tests/predict-deficiency', payload);
      setPredictionResult(res.data);
      setPredictionReadings(payload);
      setPredictionTimestamp(new Date().toISOString());
      setPredictionStale(false);
      const catKeyMap = {
        'No major nutrient deficiency': 'nd_cat_none',
        'Nitrogen deficiency': 'nd_cat_nitrogen',
        'Phosphorus deficiency': 'nd_cat_phosphorus',
        'Potassium deficiency': 'nd_cat_potassium',
        'Multiple nutrient deficiencies': 'nd_cat_multiple',
      };
      const localizedCat = catKeyMap[res.data.predicted_category]
        ? t(catKeyMap[res.data.predicted_category])
        : res.data.predicted_category;
      toast.success(`${t('nd_result_title')}: ${localizedCat}`);
    } catch (err) {
      const msg = err.response?.data?.detail || t('nd_prediction_failed');
      setPredictionResult(null);
      setPredictionReadings({});
      setPredictionTimestamp(null);
      setPredictionStale(false);
      setPredictionError(typeof msg === 'string' ? msg : JSON.stringify(msg));
      toast.error(typeof msg === 'string' ? msg : t('nd_prediction_failed'));
    } finally {
      setPredicting(false);
    }
  };

  const soilParamItems = [
    { key: 'nitrogen', label: t('nitrogen'), unit: t('mg_kg') },
    { key: 'phosphorus', label: t('phosphorus'), unit: t('mg_kg') },
    { key: 'potassium', label: t('potassium'), unit: t('mg_kg') },
    { key: 'ph', label: t('soil_ph'), unit: t('st_ph_unit') },
    { key: 'organic_matter', label: t('organic_matter'), unit: t('percent') },
    { key: 'moisture', label: t('moisture'), unit: t('percent') },
  ];

  const enteredCount = soilParamItems.filter((item) => {
    const v = formData[item.key];
    return v !== '' && v !== null && v !== undefined;
  }).length;

  return (
    <div className="page-container">
      <div className="page-header">
        <button className="back-link" onClick={() => navigate(-1)}>
          <ArrowLeft size={18} /> {t('back_to_farms') || 'Back'}
        </button>
        <div className="page-title-group">
          <TestTube size={26} className="title-icon" />
          <div>
            <h1>{t('soil_test')}</h1>
            <p className="subtitle">{t('monitor_soil')}</p>
          </div>
        </div>
      </div>

      <div className="soil-test-layout-grid">
        <div className="soil-test-left-col">
          <div className="form-card soil-test-form-card">
            <form onSubmit={handleSubmit} noValidate>
          {/* Farm Selection */}
          <div className="form-section">
            <h3 className="section-title">
              <TreePine size={18} /> {t('select_farm')}
            </h3>
            <div className="form-group">
              <label htmlFor="farm_id">{t('farm_name')}</label>
              {loadingFarms ? (
                <p className="hint-text">{t('loading')}</p>
              ) : farms.length === 0 ? (
                <div className="no-farms-alert">
                  <p>{t('no_farms')}</p>
                  <button
                    type="button"
                    className="link-button"
                    onClick={() => navigate('/farms/new')}
                  >
                    + {t('add_farm')}
                  </button>
                </div>
              ) : (
                <select
                  id="farm_id"
                  name="farm_id"
                  value={formData.farm_id}
                  onChange={handleChange}
                  className="form-control"
                >
                  <option value="">-- {t('select_farm')} ({t('optional')}) --</option>
                  {farms.map((farm) => (
                    <option key={farm.id} value={farm.id}>
                      {farm.farm_name} {farm.field_name ? `(${farm.field_name})` : ''}
                      {farm.location ? ` - ${farm.location}` : ''}
                    </option>
                  ))}
                </select>
              )}
            </div>
          </div>

          {/* Primary Nutrients (NPK) */}
          <div className="form-section">
            <h3 className="section-title">{t('soil_test')}</h3>

            <div className="form-grid-3">
              {/* Nitrogen */}
              <div className={`form-group ${errors.nitrogen ? 'has-error' : ''}`}>
                <label htmlFor="nitrogen">
                  {t('nitrogen')} * <span className="unit-badge">{t('mg_kg')}</span>
                </label>
                <input
                  type="number"
                  id="nitrogen"
                  name="nitrogen"
                  step="any"
                  min="0"
                  max="500"
                  value={formData.nitrogen}
                  onChange={handleChange}
                  placeholder="e.g. 140"
                  className="form-control"
                />
                <span className="field-hint">{t('nitrogen_desc')}</span>
                {errors.nitrogen && <span className="error-message">{errors.nitrogen}</span>}
              </div>

              {/* Phosphorus */}
              <div className={`form-group ${errors.phosphorus ? 'has-error' : ''}`}>
                <label htmlFor="phosphorus">
                  {t('phosphorus')} * <span className="unit-badge">{t('mg_kg')}</span>
                </label>
                <input
                  type="number"
                  id="phosphorus"
                  name="phosphorus"
                  step="any"
                  min="0"
                  max="500"
                  value={formData.phosphorus}
                  onChange={handleChange}
                  placeholder="e.g. 45"
                  className="form-control"
                />
                <span className="field-hint">{t('phosphorus_desc')}</span>
                {errors.phosphorus && <span className="error-message">{errors.phosphorus}</span>}
              </div>

              {/* Potassium */}
              <div className={`form-group ${errors.potassium ? 'has-error' : ''}`}>
                <label htmlFor="potassium">
                  {t('potassium')} * <span className="unit-badge">{t('mg_kg')}</span>
                </label>
                <input
                  type="number"
                  id="potassium"
                  name="potassium"
                  step="any"
                  min="0"
                  max="500"
                  value={formData.potassium}
                  onChange={handleChange}
                  placeholder="e.g. 210"
                  className="form-control"
                />
                <span className="field-hint">{t('potassium_desc')}</span>
                {errors.potassium && <span className="error-message">{errors.potassium}</span>}
              </div>
            </div>

            <div className="form-grid-3">
              {/* pH */}
              <div className={`form-group ${errors.ph ? 'has-error' : ''}`}>
                <label htmlFor="ph">
                  {t('soil_ph')} * <span className="unit-badge">0-14</span>
                </label>
                <input
                  type="number"
                  id="ph"
                  name="ph"
                  step="0.1"
                  min="0"
                  max="14"
                  value={formData.ph}
                  onChange={handleChange}
                  placeholder="e.g. 6.8"
                  className="form-control"
                />
                <span className="field-hint">{t('ph_desc')}</span>
                {errors.ph && <span className="error-message">{errors.ph}</span>}
              </div>

              {/* Organic Matter */}
              <div className={`form-group ${errors.organic_matter ? 'has-error' : ''}`}>
                <label htmlFor="organic_matter">
                  {t('organic_matter')} <span className="unit-badge">{t('percent')}</span>
                </label>
                <input
                  type="number"
                  id="organic_matter"
                  name="organic_matter"
                  step="0.1"
                  min="0"
                  max="100"
                  value={formData.organic_matter}
                  onChange={handleChange}
                  placeholder="e.g. 3.2"
                  className="form-control"
                />
                <span className="field-hint">{t('organic_matter_desc')}</span>
                {errors.organic_matter && (
                  <span className="error-message">{errors.organic_matter}</span>
                )}
              </div>

              {/* Moisture */}
              <div className={`form-group ${errors.moisture ? 'has-error' : ''}`}>
                <label htmlFor="moisture">
                  {t('moisture')} <span className="unit-badge">{t('percent')}</span>
                </label>
                <input
                  type="number"
                  id="moisture"
                  name="moisture"
                  step="0.1"
                  min="0"
                  max="100"
                  value={formData.moisture}
                  onChange={handleChange}
                  placeholder="e.g. 22"
                  className="form-control"
                />
                <span className="field-hint">{t('moisture_desc')}</span>
                {errors.moisture && <span className="error-message">{errors.moisture}</span>}
              </div>
            </div>

            {/* Notes */}
            <div className="form-group">
              <label htmlFor="notes">
                {t('notes')} ({t('optional')})
              </label>
              <textarea
                id="notes"
                name="notes"
                rows="3"
                value={formData.notes}
                onChange={handleChange}
                placeholder={t('placeholder_notes')}
                className="form-control"
              />
            </div>
          </div>

          <div className="form-actions">
            <button
              type="button"
              className="secondary-btn"
              onClick={() => navigate(-1)}
              disabled={submitting || predicting}
            >
              {t('cancel')}
            </button>
            <button
              type="button"
              className="secondary-btn"
              onClick={handlePredictDeficiency}
              disabled={submitting || predicting}
            >
              {predicting ? (
                <>
                  <span className="btn-spinner"></span> {t('nd_predicting_btn')}
                </>
              ) : (
                <>
                  <Cpu size={16} /> {t('predict_nutrient_deficiency')}
                </>
              )}
            </button>
            <button type="submit" className="primary-btn" disabled={submitting || predicting}>
              {submitting ? <span className="btn-spinner"></span> : t('submit')}
            </button>
          </div>
            </form>
          </div>
        </div>

        <aside className="soil-test-right-col" aria-label={t('st_overview_title')}>
          <div className="soil-test-overview-card">
            <div className="st-overview-header">
              <div className="st-overview-title-row">
                <ClipboardCheck size={20} />
                <h2>{t('st_overview_title')}</h2>
              </div>
              <span
                className={`st-completion-pill ${enteredCount === 6 ? 'complete' : 'pending'}`}
              >
                {enteredCount} / 6 {t('st_completed_count')}
              </span>
            </div>

            {/* A. Live Input Summary */}
            <div className="st-overview-block">
              <h3 className="st-overview-subhead">{t('st_live_summary_title')}</h3>
              <div className="st-live-summary-list">
                {soilParamItems.map((item) => {
                  const raw = formData[item.key];
                  const isEntered = raw !== '' && raw !== null && raw !== undefined;
                  const formattedVal = isEntered
                    ? item.key === 'ph'
                      ? `${raw}`
                      : `${raw} ${item.unit}`
                    : t('st_not_entered');

                  return (
                    <div
                      key={item.key}
                      className={`st-summary-row ${isEntered ? 'entered' : 'empty'}`}
                    >
                      <div className="st-summary-name">
                        {isEntered ? (
                          <CheckCircle2 size={15} className="st-status-icon entered" />
                        ) : (
                          <CircleDashed size={15} className="st-status-icon empty" />
                        )}
                        <span>{item.label}</span>
                      </div>
                      <span className={`st-summary-val ${isEntered ? 'entered' : 'empty'}`}>
                        {formattedVal}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* B. Before You Submit */}
            <div className="st-reminder-box">
              <div className="st-reminder-head">
                <Info size={16} />
                <h3>{t('st_before_submit_title')}</h3>
              </div>
              <ul>
                <li>{t('st_reminder_lab')}</li>
                <li>{t('st_reminder_units')}</li>
                <li>{t('st_reminder_farm')}</li>
              </ul>
            </div>
          </div>
        </aside>
      </div>

      {/* Full-Width Nutrient Deficiency Report Below Form & Overview */}
      <section className="st-report-section" aria-label={t('st_report_section_title')}>
        <div className="st-report-section-head">
          <div className="st-overview-title-row">
            <Cpu size={20} />
            <h2>{t('st_report_section_title')}</h2>
          </div>
        </div>

        {/* Horizontal Row of 6 Equal-Sized Compact Parameter Cards */}
        <div className="st-param-strip-grid">
          {soilParamItems.map((item) => {
            const raw = formData[item.key];
            const isEntered = raw !== '' && raw !== null && raw !== undefined;
            return (
              <div
                key={item.key}
                className={`st-param-strip-card ${isEntered ? 'entered' : 'empty'}`}
              >
                <span className="st-strip-label">{item.label}</span>
                <strong className={`st-strip-val ${isEntered ? 'entered' : 'empty'}`}>
                  {isEntered ? raw : t('st_not_entered')}
                </strong>
                <span className="st-strip-unit">{item.unit}</span>
              </div>
            );
          })}
        </div>

        {/* Gradient Boosting Deficiency Results */}
        <NutrientDeficiencyCard
          key={predictionTimestamp || 'idle'}
          prediction={predictionResult}
          readings={predictionReadings}
          timestamp={predictionTimestamp}
          loading={predicting}
          error={predictionError}
          isStale={predictionStale}
          compactPlaceholder={t('st_predict_placeholder')}
          showEmptyState={false}
          onRerun={handlePredictDeficiency}
        />
      </section>
    </div>
  );
}

export default SoilTestForm;

