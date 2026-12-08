import { useState, useEffect, useMemo } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  FileText,
  Award,
  Activity,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Sprout,
  TrendingUp,
  Printer,
  Leaf,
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

const BENCHMARKS = {
  nitrogen:       { labelKey: 'nitrogen',       unitKey: 'mg_kg',   optimalLow: 140, optimalHigh: 280, benchmarkText: '140 – 280 mg/kg' },
  phosphorus:     { labelKey: 'phosphorus',     unitKey: 'mg_kg',   optimalLow: 35,  optimalHigh: 70,  benchmarkText: '35 – 70 mg/kg' },
  potassium:      { labelKey: 'potassium',      unitKey: 'mg_kg',   optimalLow: 150, optimalHigh: 300, benchmarkText: '150 – 300 mg/kg' },
  ph:             { labelKey: 'soil_ph',        unitKey: '',        optimalLow: 6.5, optimalHigh: 7.5, benchmarkText: '6.5 – 7.5' },
  organic_matter: { labelKey: 'organic_matter', unitKey: 'percent', optimalLow: 2.5, optimalHigh: 100, benchmarkText: '> 2.5%' },
  moisture:       { labelKey: 'moisture',       unitKey: 'percent', optimalLow: 20,  optimalHigh: 60,  benchmarkText: '20 – 60%' },
};

function assessParameter(key, value, t) {
  if (value === null || value === undefined) {
    return { status: 'N/A', cssClass: '', correction: '—' };
  }

  const b = BENCHMARKS[key];
  if (!b) return { status: 'N/A', cssClass: '', correction: '—' };

  if (key === 'ph') {
    if (value >= b.optimalLow && value <= b.optimalHigh) {
      return { status: t('rep_status_optimal'), cssClass: 'healthy', correction: t('rep_action_none') };
    }
    if (value < b.optimalLow) {
      return {
        status: value < 5.5 ? t('rep_status_acidic') : t('rep_status_low'),
        cssClass: value < 5.5 ? 'poor' : 'needs-attention',
        correction: t('rep_action_lime'),
      };
    }
    return {
      status: t('rep_status_alkaline'),
      cssClass: value > 8.5 ? 'poor' : 'needs-attention',
      correction: t('rep_action_gypsum'),
    };
  }

  if (key === 'nitrogen') {
    if (value >= b.optimalLow && value <= b.optimalHigh) {
      return { status: t('rep_status_adequate'), cssClass: 'healthy', correction: t('rep_action_urea_ok') };
    }
    if (value < b.optimalLow) {
      return {
        status: value < 80 ? t('rep_status_deficient') : t('rep_status_low'),
        cssClass: value < 80 ? 'poor' : 'needs-attention',
        correction: t('rep_action_urea'),
      };
    }
    return { status: t('rep_status_high'), cssClass: 'needs-attention', correction: t('rep_action_urea_ok') };
  }

  if (key === 'phosphorus') {
    if (value >= b.optimalLow && value <= b.optimalHigh) {
      return { status: t('rep_status_adequate'), cssClass: 'healthy', correction: t('rep_action_phosphate_ok') };
    }
    if (value < b.optimalLow) {
      return {
        status: value < 20 ? t('rep_status_deficient') : t('rep_status_moderate'),
        cssClass: value < 20 ? 'poor' : 'needs-attention',
        correction: t('rep_action_phosphate'),
      };
    }
    return { status: t('rep_status_high'), cssClass: 'needs-attention', correction: t('rep_action_phosphate_ok') };
  }

  if (key === 'potassium') {
    if (value >= b.optimalLow && value <= b.optimalHigh) {
      return { status: t('rep_status_adequate'), cssClass: 'healthy', correction: t('rep_action_potash_ok') };
    }
    if (value < b.optimalLow) {
      return {
        status: value < 100 ? t('rep_status_deficient') : t('rep_status_low'),
        cssClass: value < 100 ? 'poor' : 'needs-attention',
        correction: t('rep_action_potash'),
      };
    }
    return { status: t('rep_status_high'), cssClass: 'needs-attention', correction: t('rep_action_potash_ok') };
  }

  if (key === 'organic_matter') {
    if (value >= b.optimalLow) {
      return { status: t('rep_status_rich'), cssClass: 'healthy', correction: t('rep_action_fym_ok') };
    }
    return {
      status: value < 1.5 ? t('rep_status_deficient') : t('rep_status_moderate'),
      cssClass: value < 1.5 ? 'poor' : 'needs-attention',
      correction: t('rep_action_fym'),
    };
  }

  if (key === 'moisture') {
    if (value >= b.optimalLow && value <= b.optimalHigh) {
      return { status: t('rep_status_optimal'), cssClass: 'healthy', correction: t('rep_action_none') };
    }
    if (value < b.optimalLow) {
      return {
        status: value < 10 ? t('rep_status_dry') : t('rep_status_low'),
        cssClass: value < 10 ? 'poor' : 'needs-attention',
        correction: t('rep_action_mulch'),
      };
    }
    return {
      status: t('rep_status_waterlogged'),
      cssClass: 'needs-attention',
      correction: t('rep_action_drainage'),
    };
  }

  return { status: 'N/A', cssClass: '', correction: '—' };
}

function computeHealthScore(test) {
  let score = 50;
  if (test.ph >= 6.5 && test.ph <= 7.5) score += 20;
  else if (test.ph >= 6.0 && test.ph <= 8.0) score += 12;
  else score -= 10;

  if (test.nitrogen >= 120 && test.nitrogen <= 250) score += 12;
  else if (test.nitrogen >= 80) score += 6;
  else score -= 8;

  if (test.phosphorus >= 35 && test.phosphorus <= 80) score += 10;
  else if (test.phosphorus >= 20) score += 5;
  else score -= 5;

  if (test.potassium >= 150 && test.potassium <= 300) score += 8;
  else if (test.potassium >= 100) score += 4;
  else score -= 4;

  const healthScore = Math.max(20, Math.min(96, Math.round(score)));
  const grade = healthScore >= 80 ? 'A' : healthScore >= 65 ? 'B' : healthScore >= 50 ? 'C' : 'D';
  return { healthScore, grade };
}

const CROP_DATABASE = [
  { id: 'wheat', nameEn: 'Wheat', idealPh: [6.0, 7.5], minN: 80, minP: 30, minK: 120, preferredSoil: ['Loamy', 'Clay', 'Silt'] },
  { id: 'cotton', nameEn: 'Cotton', idealPh: [6.0, 8.0], minN: 100, minP: 40, minK: 150, preferredSoil: ['Clay', 'Loamy'] },
  { id: 'groundnut', nameEn: 'Groundnut', idealPh: [6.0, 7.5], minN: 40, minP: 40, minK: 100, preferredSoil: ['Sandy', 'Loamy'] },
  { id: 'chickpea', nameEn: 'Chickpea / Gram', idealPh: [6.0, 8.0], minN: 30, minP: 35, minK: 80, preferredSoil: ['Loamy', 'Clay', 'Sandy'] },
  { id: 'mustard', nameEn: 'Mustard', idealPh: [6.2, 7.8], minN: 70, minP: 30, minK: 90, preferredSoil: ['Sandy', 'Loamy'] },
  { id: 'maize', nameEn: 'Maize', idealPh: [5.8, 7.5], minN: 110, minP: 45, minK: 130, preferredSoil: ['Loamy', 'Silt'] },
  { id: 'pearl_millet', nameEn: 'Bajra / Pearl Millet', idealPh: [6.5, 8.5], minN: 50, minP: 25, minK: 70, preferredSoil: ['Sandy', 'Loamy'] },
  { id: 'paddy', nameEn: 'Paddy / Rice', idealPh: [5.5, 7.2], minN: 100, minP: 40, minK: 120, preferredSoil: ['Clay', 'Silt'] },
];

function getTopCrops(test, soilType) {
  return CROP_DATABASE.map((crop) => {
    let score = 100;
    if (test.ph < crop.idealPh[0]) score -= (crop.idealPh[0] - test.ph) * 20;
    else if (test.ph > crop.idealPh[1]) score -= (test.ph - crop.idealPh[1]) * 18;
    if (test.nitrogen < crop.minN) score -= Math.min(25, ((crop.minN - test.nitrogen) / crop.minN) * 25);
    if (test.phosphorus < crop.minP) score -= Math.min(20, ((crop.minP - test.phosphorus) / crop.minP) * 20);
    if (test.potassium < crop.minK) score -= Math.min(10, ((crop.minK - test.potassium) / crop.minK) * 10);
    if (soilType && crop.preferredSoil.includes(soilType)) score += 5;
    return { ...crop, score: Math.max(15, Math.min(98, Math.round(score))) };
  })
    .sort((a, b) => b.score - a.score)
    .slice(0, 4);
}

function SoilReportDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { t } = useLanguage();
  const { user } = useAuth();

  const [test, setTest] = useState(null);
  const [farm, setFarm] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [offlineNotice, setOfflineNotice] = useState(false);

  useEffect(() => {
    let mounted = true;

    async function loadReport() {
      try {
        const testRes = await api.get(`/api/soil-tests/${id}`);
        const testData = testRes.data;
        if (!mounted) return;
        setTest(testData);
        setError(null);
        setOfflineNotice(false);

        let farmData = null;
        if (testData.farm_id) {
          try {
            const farmRes = await api.get(`/api/farms/${testData.farm_id}`);
            farmData = farmRes.data;
            if (mounted) setFarm(farmData);
          } catch {
            // non-critical if farm missing
          }
        }
        if (user?.id) {
          saveOfflineUserData(user.id, `report_${id}`, { test: testData, farm: farmData });
        }
      } catch (err) {
        if (!mounted) return;
        if (!err.response && user?.id) {
          const cached = loadOfflineUserData(user.id, `report_${id}`);
          if (cached?.data?.test) {
            setTest(cached.data.test);
            setFarm(cached.data.farm || null);
            setOfflineNotice(true);
            setError(null);
            return;
          }
        }
        setError(err.response?.data?.detail || t('error_occurred'));
      } finally {
        if (mounted) setLoading(false);
      }
    }

    loadReport();
    return () => {
      mounted = false;
    };
  }, [id, user?.id, t]);

  const { healthScore, grade } = useMemo(() => {
    if (!test) return { healthScore: 0, grade: 'N/A' };
    return computeHealthScore(test);
  }, [test]);

  const parameterRows = useMemo(() => {
    if (!test) return [];
    const keys = ['nitrogen', 'phosphorus', 'potassium', 'ph', 'organic_matter', 'moisture'];
    return keys.map((key) => {
      const val = test[key];
      const b = BENCHMARKS[key];
      const unitStr = b?.unitKey ? t(b.unitKey) : '';
      const assessment = assessParameter(key, val, t);
      return {
        key,
        label: b?.labelKey ? t(b.labelKey) : key,
        observed: val !== null && val !== undefined ? `${val}${unitStr ? ' ' + unitStr : ''}` : '—',
        benchmark: b?.benchmarkText || '—',
        ...assessment,
      };
    });
  }, [test, t]);

  const deficiencies = useMemo(
    () => parameterRows.filter((r) => r.cssClass === 'poor' || r.cssClass === 'needs-attention'),
    [parameterRows]
  );

  const topCrops = useMemo(() => {
    if (!test) return [];
    return getTopCrops(test, farm?.soil_type || null);
  }, [test, farm]);

  const overallSummary = useMemo(() => {
    if (!test) return '';
    const parts = [];
    if (healthScore >= 80) parts.push(t('rep_summary_excellent'));
    else if (healthScore >= 65) parts.push(t('rep_summary_good'));
    else if (healthScore >= 50) parts.push(t('rep_summary_attention'));
    else parts.push(t('rep_summary_critical'));

    if (deficiencies.length > 0) {
      parts.push(`${t('rep_summary_improve_prefix')} ${deficiencies.map((d) => d.label).join(', ')}.`);
    } else {
      parts.push(t('rep_summary_all_optimal'));
    }
    return parts.join(' ');
  }, [test, healthScore, deficiencies, t]);

  if (loading) {
    return (
      <div className="page-container">
        <div className="loading-state" style={{ padding: '80px 0', textAlign: 'center' }}>
          <div className="spinner"></div>
          <p>{t('loading')}</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="page-container">
        <div className="empty-state-card" style={{ maxWidth: 500, margin: '60px auto' }}>
          <AlertTriangle size={40} className="empty-state-icon" style={{ color: 'var(--danger)' }} />
          <h3>{t('error_occurred')}</h3>
          <p>{error}</p>
          <button
            className="primary-btn inline-btn"
            onClick={() => navigate('/reports')}
            style={{ marginTop: 16 }}
          >
            <ArrowLeft size={16} /> {t('rep_back_reports')}
          </button>
        </div>
      </div>
    );
  }

  if (!test) return null;

  const scoreColorClass =
    healthScore >= 80 ? 'text-healthy' : healthScore >= 50 ? 'text-warn' : 'text-danger';

  return (
    <div className="page-container report-page-printable">
      {offlineNotice && (
        <div className="pwa-offline-banner no-print" role="status">
          {t('pwa_offline_cached_notice')}
        </div>
      )}

      <div className="page-header-flex no-print">
        <div className="page-title-group">
          <button
            className="back-nav-btn"
            onClick={() => navigate('/reports')}
            title={t('rep_back_reports')}
          >
            <ArrowLeft size={20} />
          </button>
          <FileText size={26} className="title-icon" />
          <div>
            <h1>{t('rep_detail_title')}</h1>
            <p className="subtitle">
              #{test.id} — {new Date(test.tested_at).toLocaleDateString()}
            </p>
          </div>
        </div>

        <div className="report-action-buttons" style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
          <SpeakAdvisoryButton
            text={[
              `${farm?.farm_name || t('soil_report_label')} #${test.id}.`,
              overallSummary,
              ...(test.nutrient_deficiency?.recommended_actions || []).slice(0, 3),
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
                  `/api/soil-tests/${test.id}/pdf`,
                  `agrinex-soil-report-${test.id}.pdf`
                );
              } catch {
                toast.error(t('pdf_download_error'));
              }
            }}
          >
            <Download size={16} /> {t('pdf_download_btn')}
          </button>
          <button className="primary-btn header-action-btn" onClick={() => window.print()}>
            <Printer size={16} /> {t('rep_print_pdf')}
          </button>
        </div>
      </div>

      <div className="soil-report-sheet">
        <div className="report-doc-header">
          <div className="report-doc-brand">
            <div className="doc-logo-circle">
              <Award size={28} />
            </div>
            <div>
              <h2>{t('rep_individual_title')}</h2>
              <p className="doc-tagline">{t('rep_individual_tagline')}</p>
            </div>
          </div>

          <div className="report-meta-grid">
            <div>
              <strong>{t('rep_farmer_name')}:</strong> {user?.full_name || t('farmer_fallback')}
            </div>
            <div>
              <strong>{t('rep_test_date')}:</strong> {new Date(test.tested_at).toLocaleDateString()}
            </div>
            <div>
              <strong>{t('farm_name')}:</strong>{' '}
              {farm ? farm.farm_name : test.farm_id ? `${t('field')} #${test.farm_id}` : t('no_farm_selected')}
            </div>
            <div>
              <strong>{t('field')}:</strong> {farm?.field_name || '—'}
            </div>
            <div>
              <strong>{t('soil_type')}:</strong> {farm?.soil_type || t('not_specified')}
            </div>
            <div>
              <strong>{t('status')}:</strong>{' '}
              <span className={`status ${test.status?.toLowerCase().replace(' ', '-')}`}>
                {t(test.status?.toLowerCase().replace(' ', '_')) || test.status}
              </span>
            </div>
          </div>
        </div>

        {/* Score & Health Banner */}
        <div className="report-score-banner">
          <div className="score-block">
            <span className="score-super">{t('rep_health_index')}</span>
            <div className="score-main-val">
              <span className={`big-num ${scoreColorClass}`}>{healthScore}</span>
              <span className="max-num">/ 100</span>
            </div>
            <span className="score-grade-tag">
              {t('rep_rating')}: {grade}
            </span>
          </div>

          <div className="score-details-list">
            <div className="score-stat-cell">
              <span className="cell-label">{t('soil_ph')}</span>
              <span className={`cell-val ${test.ph >= 6.5 && test.ph <= 7.5 ? 'text-healthy' : 'text-warn'}`}>
                {test.ph}
              </span>
              <span className="cell-hint">{t('rep_ideal_ph')}</span>
            </div>
            <div className="score-stat-cell">
              <span className="cell-label">{t('nitrogen')}</span>
              <span className="cell-val">
                {test.nitrogen} {t('mg_kg')}
              </span>
              <span className="cell-hint">{t('rep_target_140')}</span>
            </div>
            <div className="score-stat-cell">
              <span className="cell-label">{t('phosphorus')}</span>
              <span className="cell-val">
                {test.phosphorus} {t('mg_kg')}
              </span>
              <span className="cell-hint">{t('rep_target_35')}</span>
            </div>
            <div className="score-stat-cell">
              <span className="cell-label">{t('potassium')}</span>
              <span className="cell-val">
                {test.potassium} {t('mg_kg')}
              </span>
              <span className="cell-hint">{t('rep_target_150')}</span>
            </div>
          </div>
        </div>

        {/* Overall Summary */}
        <div className="report-section-box">
          <h3 className="report-box-title">
            <Leaf size={18} /> {t('rep_overall_summary_title')}
          </h3>
          <div className="report-summary-text">
            <p>{overallSummary}</p>
            {test.notes && (
              <div className="report-notes-block">
                <strong>{t('rep_farmer_notes')}:</strong> {test.notes}
              </div>
            )}
          </div>
        </div>

        {/* Detailed Nutrient Table */}
        <div className="report-section-box">
          <h3 className="report-box-title">
            <Activity size={18} /> {t('rep_detailed_table_title')}
          </h3>

          <div className="table-container">
            <table>
              <thead>
                <tr>
                  <th>{t('rep_col_param')}</th>
                  <th>{t('rep_col_observed')}</th>
                  <th>{t('rep_col_benchmark')}</th>
                  <th>{t('rep_col_status')}</th>
                  <th>{t('rep_col_action')}</th>
                </tr>
              </thead>
              <tbody>
                {parameterRows.map((row) => (
                  <tr key={row.key}>
                    <td>
                      <strong>{row.label}</strong>
                    </td>
                    <td>{row.observed}</td>
                    <td>{row.benchmark}</td>
                    <td>
                      <span className={`status ${row.cssClass}`}>{row.status}</span>
                    </td>
                    <td className="correction-cell">{row.correction}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* AI Nutrient Deficiency Prediction */}
        {test.nutrient_deficiency && (
          <>
            <NutrientDeficiencyCard
              prediction={test.nutrient_deficiency}
              readings={{
                nitrogen: test.nitrogen,
                phosphorus: test.phosphorus,
                potassium: test.potassium,
                ph: test.ph,
                organic_matter: test.organic_matter,
                moisture: test.moisture,
              }}
              timestamp={test.tested_at}
            />
            <NutrientModelInfoPanel />
          </>
        )}

        {/* AI Model Insights */}
        <AiModelInsights
          soilTestId={test.id}
          soilImageId={test.soil_image_id || null}
          farmId={test.farm_id || null}
          readings={{
            nitrogen: test.nitrogen,
            phosphorus: test.phosphorus,
            potassium: test.potassium,
            ph: test.ph,
            organic_matter: test.organic_matter,
            moisture: test.moisture,
          }}
        />

        {/* Deficiencies */}
        {deficiencies.length > 0 && (
          <div className="report-section-box">
            <h3 className="report-box-title">
              <AlertTriangle size={18} /> {t('rep_deficiencies_title')}
            </h3>
            <div className="deficiency-cards-row">
              {deficiencies.map((d) => (
                <div key={d.key} className={`deficiency-card ${d.cssClass}`}>
                  <div className="deficiency-card-header">
                    {d.cssClass === 'poor' ? <XCircle size={18} /> : <AlertTriangle size={18} />}
                    <span className="deficiency-param-name">{d.label}</span>
                    <span className={`status ${d.cssClass}`}>{d.status}</span>
                  </div>
                  <p className="deficiency-correction">{d.correction}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Crop Suitability */}
        <div className="report-section-box">
          <h3 className="report-box-title">
            <Sprout size={18} /> {t('rep_crop_suitability_title')}
          </h3>
          <div className="report-crop-grid">
            {topCrops.map((crop) => (
              <div key={crop.id} className="report-crop-chip">
                <div className="crop-chip-name">{t(`crop_${crop.id}`)}</div>
                <div
                  className={`crop-chip-score ${
                    crop.score >= 80 ? 'high-match' : crop.score >= 60 ? 'medium-match' : 'low-match'
                  }`}
                >
                  {crop.score}%
                </div>
              </div>
            ))}
          </div>
          <p className="text-muted" style={{ marginTop: 10, fontSize: 12 }}>
            {t('rep_crop_suitability_note')}
          </p>
        </div>

        {/* Improvement Recommendations */}
        <div className="report-section-box">
          <h3 className="report-box-title">
            <TrendingUp size={18} /> {t('rep_improvement_recs_title')}
          </h3>
          <div className="improvement-recs-list">
            {test.ph < 6.5 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>
                  <strong>{t('soil_ph')}:</strong> {t('rep_action_lime')}
                </div>
              </div>
            )}
            {test.ph > 7.5 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>
                  <strong>{t('soil_ph')}:</strong> {t('rep_action_gypsum')}
                </div>
              </div>
            )}
            {test.nitrogen < 140 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>
                  <strong>{t('nitrogen')}:</strong> {t('rep_action_urea')}
                </div>
              </div>
            )}
            {test.phosphorus < 35 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>
                  <strong>{t('phosphorus')}:</strong> {t('rep_action_phosphate')}
                </div>
              </div>
            )}
            {test.potassium < 150 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>
                  <strong>{t('potassium')}:</strong> {t('rep_action_potash')}
                </div>
              </div>
            )}
            {test.organic_matter !== null && test.organic_matter < 2.5 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>
                  <strong>{t('organic_matter')}:</strong> {t('rep_action_fym')}
                </div>
              </div>
            )}
            {test.moisture !== null && test.moisture < 20 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>
                  <strong>{t('moisture')}:</strong> {t('rep_action_mulch')}
                </div>
              </div>
            )}
            {deficiencies.length === 0 && (
              <div className="improvement-rec-item">
                <CheckCircle2 size={16} className="rec-icon" />
                <div>{t('rep_summary_all_optimal')}</div>
              </div>
            )}
          </div>
        </div>

        {/* Interactive Fertilizer Dosage & Stage-wise Schedule */}
        <div className="no-print">
          <FertilizerSchedulePanel
            soilTest={test}
            soilTestId={test.id}
            farmId={test.farm_id}
            defaultAreaAcres={farm?.area}
            soilType={farm?.soil_type}
            compact
          />
        </div>

        <div className="report-signature-block">
          <div>
            <p className="sig-title">{t('rep_sig_verified_by')}:</p>
            <p className="sig-name">{t('rep_sig_platform')}</p>
            <span className="sig-id">
              Report ID: AGX-{test.id}-{new Date(test.tested_at).getFullYear()}
            </span>
          </div>
          <div className="sig-box">
            <div className="sig-line"></div>
            <p className="sig-title">{t('rep_sig_analyst')}</p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default SoilReportDetail;
