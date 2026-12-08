import { useState, useEffect, useMemo } from 'react';
import {
  FileText,
  Printer,
  TreePine,
  Award,
  Calendar,
  Activity,
  Eye,
  Download,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useLanguage } from '../context/useLanguage';
import { useAuth } from '../context/useAuth';
import api from '../api/axios';
import { downloadAuthenticatedPdf } from '../utils/downloadPdf';
import { saveOfflineUserData, loadOfflineUserData } from '../utils/offlineCache';

function Reports() {
  const { t } = useLanguage();
  const { user } = useAuth();
  const navigate = useNavigate();

  const [farms, setFarms] = useState([]);
  const [tests, setTests] = useState([]);
  const [selectedFarmId, setSelectedFarmId] = useState('all');
  const [offlineNotice, setOfflineNotice] = useState(false);
  const [docStamp] = useState(() => Date.now().toString().slice(-8));

  useEffect(() => {
    async function loadReportData() {
      try {
        const [farmsRes, testsRes] = await Promise.allSettled([
          api.get('/api/farms'),
          api.get('/api/soil-tests'),
        ]);

        const bothNetworkFailed =
          farmsRes.status === 'rejected' &&
          !farmsRes.reason?.response &&
          testsRes.status === 'rejected' &&
          !testsRes.reason?.response;

        if (bothNetworkFailed && user?.id) {
          const cached = loadOfflineUserData(user.id, 'reports_list');
          if (cached?.data) {
            setFarms(cached.data.farms || []);
            setTests(cached.data.tests || []);
            setOfflineNotice(true);
            return;
          }
        }

        const nextFarms =
          farmsRes.status === 'fulfilled' && Array.isArray(farmsRes.value.data)
            ? farmsRes.value.data
            : [];
        const nextTests =
          testsRes.status === 'fulfilled' && Array.isArray(testsRes.value.data)
            ? testsRes.value.data
            : [];

        setFarms(nextFarms);
        setTests(nextTests);
        setOfflineNotice(false);

        if (user?.id && (farmsRes.status === 'fulfilled' || testsRes.status === 'fulfilled')) {
          saveOfflineUserData(user.id, 'reports_list', { farms: nextFarms, tests: nextTests });
        }
      } catch (err) {
        console.error('Failed to load report data', err);
      }
    }

    loadReportData();
  }, [user?.id]);

  const filteredTests = useMemo(() => {
    if (selectedFarmId === 'all') return tests;
    const farmIdNum = parseInt(selectedFarmId, 10);
    return tests.filter((item) => item.farm_id === farmIdNum);
  }, [tests, selectedFarmId]);

  const selectedFarmObj = useMemo(() => {
    if (selectedFarmId === 'all') return null;
    return farms.find((f) => f.id === parseInt(selectedFarmId, 10));
  }, [farms, selectedFarmId]);

  const metrics = useMemo(() => {
    if (filteredTests.length === 0) {
      return {
        avgPh: 0,
        avgN: 0,
        avgP: 0,
        avgK: 0,
        avgOm: 0,
        avgMoisture: 0,
        healthScore: 0,
        grade: 'N/A',
        healthyPercent: 0,
      };
    }

    const count = filteredTests.length;
    const sumPh = filteredTests.reduce((acc, cur) => acc + cur.ph, 0);
    const sumN = filteredTests.reduce((acc, cur) => acc + cur.nitrogen, 0);
    const sumP = filteredTests.reduce((acc, cur) => acc + cur.phosphorus, 0);
    const sumK = filteredTests.reduce((acc, cur) => acc + cur.potassium, 0);
    const sumOm = filteredTests.reduce((acc, cur) => acc + (cur.organic_matter || 0), 0);
    const sumMoist = filteredTests.reduce((acc, cur) => acc + (cur.moisture || 0), 0);
    const healthyCount = filteredTests.filter((item) => item.status === 'Healthy').length;

    const avgPh = Number((sumPh / count).toFixed(2));
    const avgN = Number((sumN / count).toFixed(1));
    const avgP = Number((sumP / count).toFixed(1));
    const avgK = Number((sumK / count).toFixed(1));
    const avgOm = Number((sumOm / count).toFixed(1));
    const avgMoisture = Number((sumMoist / count).toFixed(1));

    let score = 50;
    if (avgPh >= 6.5 && avgPh <= 7.5) score += 20;
    else if (avgPh >= 6.0 && avgPh <= 8.0) score += 12;
    else score -= 10;

    if (avgN >= 120 && avgN <= 250) score += 12;
    else if (avgN >= 80) score += 6;
    else score -= 8;

    if (avgP >= 35 && avgP <= 80) score += 10;
    else if (avgP >= 20) score += 5;
    else score -= 5;

    if (avgK >= 150 && avgK <= 300) score += 8;
    else if (avgK >= 100) score += 4;
    else score -= 4;

    const healthScore = Math.max(20, Math.min(96, Math.round(score)));
    let grade;
    if (healthScore >= 80) grade = 'A';
    else if (healthScore >= 65) grade = 'B';
    else if (healthScore >= 50) grade = 'C';
    else grade = 'D';

    return {
      avgPh,
      avgN,
      avgP,
      avgK,
      avgOm,
      avgMoisture,
      healthScore,
      grade,
      healthyPercent: Math.round((healthyCount / count) * 100),
    };
  }, [filteredTests]);

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="page-container report-page-printable">
      {offlineNotice && (
        <div className="pwa-offline-banner no-print" role="status">
          {t('pwa_offline_cached_notice')}
        </div>
      )}

      <div className="page-header-flex no-print">
        <div className="page-title-group">
          <FileText size={26} className="title-icon" />
          <div>
            <h1>{t('reports')}</h1>
            <p className="subtitle">{t('reports_subtitle')}</p>
          </div>
        </div>

        <div className="report-action-buttons">
          <button className="primary-btn header-action-btn" onClick={handlePrint}>
            <Printer size={16} /> {t('rep_print_pdf')}
          </button>
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="filter-bar no-print">
        <div className="filter-group">
          <TreePine size={16} className="filter-icon" />
          <label htmlFor="report-farm-select">{t('rep_filter_by_farm')}:</label>
          <select
            id="report-farm-select"
            value={selectedFarmId}
            onChange={(e) => setSelectedFarmId(e.target.value)}
            className="filter-select"
          >
            <option value="all">{t('rep_all_farms')}</option>
            {farms.map((f) => (
              <option key={f.id} value={f.id}>
                {f.farm_name} {f.field_name ? `(${f.field_name})` : ''}
              </option>
            ))}
          </select>
        </div>
        <div className="record-count">
          <strong>{filteredTests.length}</strong> {t('rep_analyzing_records')}
        </div>
      </div>

      {/* Report Container */}
      <div className="soil-report-sheet">
        <div className="report-doc-header">
          <div className="report-doc-brand">
            <div className="doc-logo-circle">
              <Award size={28} />
            </div>
            <div>
              <h2>{t('rep_cert_title')}</h2>
              <p className="doc-tagline">{t('rep_cert_tagline')}</p>
            </div>
          </div>

          <div className="report-meta-grid">
            <div>
              <strong>{t('rep_farmer_name')}:</strong> {user?.full_name || t('farmer_fallback')}
            </div>
            <div>
              <strong>{t('rep_report_date')}:</strong> {new Date().toLocaleDateString()}
            </div>
            <div>
              <strong>{t('rep_field_target')}:</strong>{' '}
              {selectedFarmObj ? selectedFarmObj.farm_name : t('rep_all_registered_farms')}
            </div>
            <div>
              <strong>{t('soil_type')}:</strong> {selectedFarmObj?.soil_type || t('rep_mixed_loamy')}
            </div>
          </div>
        </div>

        {/* Score & Health Summary */}
        <div className="report-score-banner">
          <div className="score-block">
            <span className="score-super">{t('rep_health_index')}</span>
            <div className="score-main-val">
              <span className="big-num">{metrics.healthScore}</span>
              <span className="max-num">/ 100</span>
            </div>
            <span className="score-grade-tag">
              {t('rep_rating')}: {metrics.grade}
            </span>
          </div>

          <div className="score-details-list">
            <div className="score-stat-cell">
              <span className="cell-label">{t('rep_avg_ph')}</span>
              <span
                className={`cell-val ${
                  metrics.avgPh >= 6.5 && metrics.avgPh <= 7.5 ? 'text-healthy' : 'text-warn'
                }`}
              >
                {metrics.avgPh || '-'}
              </span>
              <span className="cell-hint">{t('rep_ideal_ph')}</span>
            </div>
            <div className="score-stat-cell">
              <span className="cell-label">{t('rep_avg_n')}</span>
              <span className="cell-val">
                {metrics.avgN} {t('mg_kg')}
              </span>
              <span className="cell-hint">{t('rep_target_140')}</span>
            </div>
            <div className="score-stat-cell">
              <span className="cell-label">{t('rep_avg_p')}</span>
              <span className="cell-val">
                {metrics.avgP} {t('mg_kg')}
              </span>
              <span className="cell-hint">{t('rep_target_35')}</span>
            </div>
            <div className="score-stat-cell">
              <span className="cell-label">{t('rep_avg_k')}</span>
              <span className="cell-val">
                {metrics.avgK} {t('mg_kg')}
              </span>
              <span className="cell-hint">{t('rep_target_150')}</span>
            </div>
          </div>
        </div>

        {/* Detailed Parameter Audit Table */}
        <div className="report-section-box">
          <h3 className="report-box-title">
            <Activity size={18} /> {t('rep_audit_title')}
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
                <tr>
                  <td>
                    <strong>{t('soil_ph')}</strong>
                  </td>
                  <td>{metrics.avgPh}</td>
                  <td>6.5 – 7.5</td>
                  <td>
                    <span
                      className={`status ${
                        metrics.avgPh >= 6.5 && metrics.avgPh <= 7.5
                          ? 'healthy'
                          : metrics.avgPh < 6.0 || metrics.avgPh > 8.0
                          ? 'poor'
                          : 'needs-attention'
                      }`}
                    >
                      {metrics.avgPh >= 6.5 && metrics.avgPh <= 7.5
                        ? t('rep_status_optimal')
                        : metrics.avgPh < 6.5
                        ? t('rep_status_acidic')
                        : t('rep_status_alkaline')}
                    </span>
                  </td>
                  <td>
                    {metrics.avgPh < 6.5
                      ? t('rep_action_lime')
                      : metrics.avgPh > 7.5
                      ? t('rep_action_gypsum')
                      : t('rep_action_none')}
                  </td>
                </tr>

                <tr>
                  <td>
                    <strong>{t('nitrogen')}</strong>
                  </td>
                  <td>
                    {metrics.avgN} {t('mg_kg')}
                  </td>
                  <td>140 – 280 {t('mg_kg')}</td>
                  <td>
                    <span
                      className={`status ${
                        metrics.avgN >= 140
                          ? 'healthy'
                          : metrics.avgN < 80
                          ? 'poor'
                          : 'needs-attention'
                      }`}
                    >
                      {metrics.avgN >= 140
                        ? t('rep_status_adequate')
                        : metrics.avgN < 80
                        ? t('rep_status_deficient')
                        : t('rep_status_low')}
                    </span>
                  </td>
                  <td>{metrics.avgN < 140 ? t('rep_action_urea') : t('rep_action_urea_ok')}</td>
                </tr>

                <tr>
                  <td>
                    <strong>{t('phosphorus')}</strong>
                  </td>
                  <td>
                    {metrics.avgP} {t('mg_kg')}
                  </td>
                  <td>35 – 70 {t('mg_kg')}</td>
                  <td>
                    <span
                      className={`status ${
                        metrics.avgP >= 35
                          ? 'healthy'
                          : metrics.avgP < 20
                          ? 'poor'
                          : 'needs-attention'
                      }`}
                    >
                      {metrics.avgP >= 35
                        ? t('rep_status_adequate')
                        : metrics.avgP < 20
                        ? t('rep_status_deficient')
                        : t('rep_status_moderate')}
                    </span>
                  </td>
                  <td>
                    {metrics.avgP < 35 ? t('rep_action_phosphate') : t('rep_action_phosphate_ok')}
                  </td>
                </tr>

                <tr>
                  <td>
                    <strong>{t('potassium')}</strong>
                  </td>
                  <td>
                    {metrics.avgK} {t('mg_kg')}
                  </td>
                  <td>150 – 300 {t('mg_kg')}</td>
                  <td>
                    <span
                      className={`status ${
                        metrics.avgK >= 150
                          ? 'healthy'
                          : metrics.avgK < 100
                          ? 'poor'
                          : 'needs-attention'
                      }`}
                    >
                      {metrics.avgK >= 150
                        ? t('rep_status_adequate')
                        : metrics.avgK < 100
                        ? t('rep_status_deficient')
                        : t('rep_status_low')}
                    </span>
                  </td>
                  <td>{metrics.avgK < 150 ? t('rep_action_potash') : t('rep_action_potash_ok')}</td>
                </tr>

                <tr>
                  <td>
                    <strong>{t('organic_matter')}</strong>
                  </td>
                  <td>{metrics.avgOm}%</td>
                  <td>&gt; 2.5%</td>
                  <td>
                    <span className={`status ${metrics.avgOm >= 2.5 ? 'healthy' : 'needs-attention'}`}>
                      {metrics.avgOm >= 2.5 ? t('rep_status_rich') : t('rep_status_moderate')}
                    </span>
                  </td>
                  <td>{metrics.avgOm < 2.5 ? t('rep_action_fym') : t('rep_action_fym_ok')}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        {/* Historical Log */}
        <div className="report-section-box">
          <h3 className="report-box-title">
            <Calendar size={18} /> {t('rep_test_log_title')}
          </h3>

          {filteredTests.length === 0 ? (
            <p className="text-muted">{t('rep_no_records')}</p>
          ) : (
            <div className="table-container">
              <table>
                <thead>
                  <tr>
                    <th>{t('date')}</th>
                    <th>{t('field')}</th>
                    <th>{t('soil_ph')}</th>
                    <th>N ({t('mg_kg')})</th>
                    <th>P ({t('mg_kg')})</th>
                    <th>K ({t('mg_kg')})</th>
                    <th>{t('status')}</th>
                    <th className="no-print">{t('view_details')}</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredTests.map((item) => (
                    <tr
                      key={item.id}
                      className="clickable-report-row"
                      onClick={() => navigate(`/reports/${item.id}`)}
                    >
                      <td>{new Date(item.tested_at).toLocaleDateString()}</td>
                      <td>
                        {farms.find((f) => f.id === item.farm_id)?.farm_name ||
                          (item.farm_id ? `${t('field')} #${item.farm_id}` : '-')}
                      </td>
                      <td>{item.ph}</td>
                      <td>{item.nitrogen}</td>
                      <td>{item.phosphorus}</td>
                      <td>{item.potassium}</td>
                      <td>
                        <span className={`status ${item.status?.toLowerCase().replace(' ', '-')}`}>
                          {t(item.status?.toLowerCase().replace(' ', '_')) || item.status}
                        </span>
                      </td>
                      <td className="no-print">
                        <div style={{ display: 'inline-flex', gap: 6, flexWrap: 'wrap' }}>
                          <button
                            className="view-report-btn"
                            onClick={(e) => {
                              e.stopPropagation();
                              navigate(`/reports/${item.id}`);
                            }}
                          >
                            <Eye size={15} /> {t('rep_view_btn')}
                          </button>
                          <button
                            type="button"
                            className="view-report-btn"
                            onClick={async (e) => {
                              e.stopPropagation();
                              try {
                                await downloadAuthenticatedPdf(
                                  `/api/soil-tests/${item.id}/pdf`,
                                  `agrinex-soil-report-${item.id}.pdf`
                                );
                              } catch {
                                toast.error(t('pdf_download_error'));
                              }
                            }}
                          >
                            <Download size={15} /> {t('pdf_download_btn')}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="report-signature-block">
          <div>
            <p className="sig-title">{t('rep_sig_verified_by')}:</p>
            <p className="sig-name">{t('rep_sig_platform')}</p>
            <span className="sig-id">Doc ID: AGX-{docStamp}</span>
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

export default Reports;
