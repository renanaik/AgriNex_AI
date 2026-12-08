import { useState, useEffect, useCallback } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  History,
  Plus,
  Filter,
  Trash2,
  Clock,
  Sparkles,
  TestTube,
  Image as ImageIcon,
  MapPin,
  TrendingDown,
  TrendingUp,
  Minus,
  AlertTriangle,
  Activity,
} from 'lucide-react';
import toast from 'react-hot-toast';
import { useLanguage } from '../context/useLanguage';
import { useAuth } from '../context/useAuth';
import api from '../api/axios';
import { saveOfflineUserData, loadOfflineUserData } from '../utils/offlineCache';
import SoilTrendChart from '../components/SoilTrendChart';

function SoilHistory() {
  const { language, t } = useLanguage();
  const { user } = useAuth();
  const userId = user?.id;
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const initialFarmFilter = searchParams.get('farm_id') || '';

  const [farms, setFarms] = useState([]);
  const [tests, setTests] = useState([]);
  const [selectedFarm, setSelectedFarm] = useState(initialFarmFilter);
  const [loading, setLoading] = useState(true);
  const [deletingId, setDeletingId] = useState(null);
  const [offlineNotice, setOfflineNotice] = useState(false);

  // View mode: 'tests' | 'timeline'
  const [activeTab, setActiveTab] = useState('tests');
  const [farmHistoryData, setFarmHistoryData] = useState(null);
  const [loadingHistory, setLoadingHistory] = useState(false);

  // Load farms for filter dropdown
  useEffect(() => {
    api
      .get('/api/farms')
      .then((res) => {
        if (Array.isArray(res.data)) {
          setFarms(res.data);
          if (userId) saveOfflineUserData(userId, 'history_farms', res.data);
        }
      })
      .catch(() => {
        if (userId) {
          const cachedFarms = loadOfflineUserData(userId, 'history_farms');
          if (cachedFarms?.data) setFarms(cachedFarms.data);
        }
      });
  }, [userId]);

  const loadTests = useCallback(
    async (farmId) => {
      const bucket = farmId ? `history_tests_${farmId}` : 'history_tests_all';
      try {
        const url = farmId ? `/api/soil-tests?farm_id=${farmId}` : '/api/soil-tests';
        const res = await api.get(url);
        const list = Array.isArray(res.data) ? res.data : [];
        setTests(list);
        setOfflineNotice(false);
        if (userId) saveOfflineUserData(userId, bucket, list);
      } catch (err) {
        if (!err.response && userId) {
          const cached = loadOfflineUserData(userId, bucket);
          if (cached?.data) {
            setTests(cached.data);
            setOfflineNotice(true);
            return;
          }
        }
        toast.error(err.response?.data?.detail || t('error_occurred'));
      } finally {
        setLoading(false);
      }
    },
    [userId, t]
  );

  const loadFarmHistory = useCallback(
    async (farmId) => {
      if (!farmId) {
        setFarmHistoryData(null);
        return;
      }
      const bucket = `history_timeline_${farmId}_${language}`;
      try {
        const res = await api.get(`/api/farms/${farmId}/history`);
        setFarmHistoryData(res.data);
        if (userId) saveOfflineUserData(userId, bucket, res.data);
      } catch (err) {
        if (!err.response && userId) {
          const cached = loadOfflineUserData(userId, bucket);
          if (cached?.data) {
            setFarmHistoryData(cached.data);
            setOfflineNotice(true);
            return;
          }
        }
        setFarmHistoryData(null);
      } finally {
        setLoadingHistory(false);
      }
    },
    [userId, language]
  );

  useEffect(() => {
    Promise.resolve().then(() => {
      setLoading(true);
      loadTests(selectedFarm);
      if (selectedFarm) {
        setLoadingHistory(true);
        loadFarmHistory(selectedFarm);
      } else {
        setFarmHistoryData(null);
      }
    });
  }, [selectedFarm, loadTests, loadFarmHistory]);

  const handleFarmFilterChange = (e) => {
    const val = e.target.value;
    setSelectedFarm(val);
    if (val) {
      setSearchParams({ farm_id: val });
    } else {
      setSearchParams({});
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm(`${t('confirm_delete')}`)) return;

    try {
      setDeletingId(id);
      await api.delete(`/api/soil-tests/${id}`);
      toast.success(t('test_deleted'));
      setTests((prev) => prev.filter((t) => t.id !== id));
      if (selectedFarm) loadFarmHistory(selectedFarm);
    } catch (err) {
      toast.error(err.response?.data?.detail || t('err_delete_test'));
    } finally {
      setDeletingId(null);
    }
  };

  const getFarmName = (farmId) => {
    if (!farmId) return t('no_farm_selected');
    const f = farms.find((farm) => farm.id === farmId);
    if (!f) return `${t('farm_item_prefix')} #${farmId}`;
    return f.farm_name + (f.field_name ? ` (${f.field_name})` : '');
  };

  const getStatusClass = (status) => {
    switch (status?.toLowerCase()) {
      case 'healthy':
        return 'healthy';
      case 'needs attention':
        return 'needs-attention';
      case 'poor':
        return 'poor';
      default:
        return '';
    }
  };

  return (
    <div className="page-container">
      {offlineNotice && (
        <div className="pwa-offline-banner" role="status">
          {t('pwa_offline_cached_notice')}
        </div>
      )}
      <div className="page-header-flex">
        <div className="page-title-group">
          <History size={26} className="title-icon" />
          <div>
            <h1>{t('soil_history')}</h1>
            <p className="subtitle">{t('history_subtitle')}</p>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 10 }}>
          <button className="secondary-btn" onClick={() => navigate('/upload')}>
            <ImageIcon size={16} /> {t('upload_image')}
          </button>
          <button className="primary-btn header-action-btn" onClick={() => navigate('/soil-test')}>
            <Plus size={18} /> {t('add_soil_test')}
          </button>
        </div>
      </div>

      {/* Tabs & Farm Filter Toolbar */}
      <div className="filter-bar" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div className="filter-group">
            <Filter size={16} className="filter-icon" />
            <label htmlFor="farm-filter">{t('select_farm')}:</label>
            <select
              id="farm-filter"
              value={selectedFarm}
              onChange={handleFarmFilterChange}
              className="filter-select"
            >
              <option value="">{t('all_farms')}</option>
              {farms.map((farm) => (
                <option key={farm.id} value={farm.id}>
                  {farm.farm_name} {farm.field_name ? `(${farm.field_name})` : ''}
                </option>
              ))}
            </select>
          </div>

          <div style={{ display: 'inline-flex', background: '#f1f5f9', borderRadius: 8, padding: 3 }}>
            <button
              type="button"
              onClick={() => setActiveTab('tests')}
              style={{
                border: 'none',
                background: activeTab === 'tests' ? '#ffffff' : 'transparent',
                fontWeight: activeTab === 'tests' ? 600 : 400,
                color: activeTab === 'tests' ? '#0f172a' : '#64748b',
                padding: '6px 14px',
                borderRadius: 6,
                cursor: 'pointer',
                boxShadow: activeTab === 'tests' ? '0 1px 3px rgba(0,0,0,0.1)' : 'none',
                fontSize: 13,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <TestTube size={14} /> {t('history_tab_tests')} ({tests.length})
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('timeline')}
              style={{
                border: 'none',
                background: activeTab === 'timeline' ? '#ffffff' : 'transparent',
                fontWeight: activeTab === 'timeline' ? 600 : 400,
                color: activeTab === 'timeline' ? '#0f172a' : '#64748b',
                padding: '6px 14px',
                borderRadius: 6,
                cursor: 'pointer',
                boxShadow: activeTab === 'timeline' ? '0 1px 3px rgba(0,0,0,0.1)' : 'none',
                fontSize: 13,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <Clock size={14} /> {t('history_tab_timeline')}
            </button>

            <button
              type="button"
              onClick={() => setActiveTab('trends')}
              style={{
                border: 'none',
                background: activeTab === 'trends' ? '#ffffff' : 'transparent',
                fontWeight: activeTab === 'trends' ? 600 : 400,
                color: activeTab === 'trends' ? '#0f172a' : '#64748b',
                padding: '6px 14px',
                borderRadius: 6,
                cursor: 'pointer',
                boxShadow: activeTab === 'trends' ? '0 1px 3px rgba(0,0,0,0.1)' : 'none',
                fontSize: 13,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
              }}
            >
              <Activity size={14} /> {t('history_tab_trends')}
              {farmHistoryData?.degradation_analysis?.alerts?.length > 0 && (
                <span
                  style={{
                    background: '#fef2f2',
                    color: '#dc2626',
                    border: '1px solid #fecaca',
                    borderRadius: 999,
                    padding: '1px 6px',
                    fontSize: 11,
                    fontWeight: 700,
                  }}
                >
                  {farmHistoryData.degradation_analysis.alerts.length}
                </span>
              )}
            </button>
          </div>
        </div>

        <div className="record-count">
          {t('history_showing')} <strong>{tests.length}</strong> {t('history_records_word')}
        </div>
      </div>

      {/* Tab 1: Structured Soil Test Table */}
      {activeTab === 'tests' && (
        <div className="table-container">
          {loading ? (
            <div className="loading-state">
              <div className="spinner"></div>
              <p>{t('loading')}</p>
            </div>
          ) : tests.length === 0 ? (
            <div className="empty-state">
              <p>{t('no_tests')}</p>
              <button className="primary-btn inline-btn" onClick={() => navigate('/soil-test')}>
                + {t('add_soil_test')}
              </button>
            </div>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>{t('field')}</th>
                  <th>{t('date')}</th>
                  <th>{t('soil_ph')}</th>
                  <th>{t('nitrogen')}</th>
                  <th>{t('phosphorus')}</th>
                  <th>{t('potassium')}</th>
                  <th>{t('organic_matter')}</th>
                  <th>{t('moisture')}</th>
                  <th>{t('status')}</th>
                  <th>{t('history_linked_photo')}</th>
                  <th>{t('actions')}</th>
                </tr>
              </thead>
              <tbody>
                {tests.map((item) => (
                  <tr key={item.id}>
                    <td className="field-cell">
                      <strong>{getFarmName(item.farm_id)}</strong>
                      {item.notes && <span className="notes-tooltip">{item.notes}</span>}
                    </td>
                    <td>{new Date(item.tested_at).toLocaleDateString()}</td>
                    <td>
                      <strong>{item.ph}</strong>
                    </td>
                    <td>
                      {item.nitrogen} <span className="unit-label">{t('mg_kg')}</span>
                    </td>
                    <td>
                      {item.phosphorus} <span className="unit-label">{t('mg_kg')}</span>
                    </td>
                    <td>
                      {item.potassium} <span className="unit-label">{t('mg_kg')}</span>
                    </td>
                    <td>{item.organic_matter !== null ? `${item.organic_matter}%` : '-'}</td>
                    <td>{item.moisture !== null ? `${item.moisture}%` : '-'}</td>
                    <td>
                      <span className={`status ${getStatusClass(item.status)}`}>
                        {t(item.status.toLowerCase().replace(' ', '_')) || item.status}
                      </span>
                    </td>
                    <td>
                      {item.soil_image_id ? (
                        <span style={{ fontSize: 12, color: '#2563eb', fontWeight: 500 }}>
                          #{item.soil_image_id}
                        </span>
                      ) : (
                        <span style={{ fontSize: 12, color: '#94a3b8' }}>{t('history_none')}</span>
                      )}
                    </td>
                    <td>
                      <button
                        className="action-icon-btn delete-btn"
                        onClick={() => handleDelete(item.id)}
                        disabled={deletingId === item.id}
                        title={t('delete')}
                      >
                        <Trash2 size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {/* Tab 2: Chronological Farm Analysis Timeline */}
      {activeTab === 'timeline' && (
        <div>
          {!selectedFarm ? (
            <div className="empty-state-card" style={{ padding: 36, textAlign: 'center', background: '#fff' }}>
              <MapPin size={40} style={{ color: '#94a3b8', margin: '0 auto 12px' }} />
              <h3>{t('history_select_farm_title')}</h3>
              <p style={{ color: '#64748b', maxWidth: 480, margin: '0 auto 16px' }}>
                {t('history_select_farm_desc')}
              </p>
            </div>
          ) : loadingHistory ? (
            <div className="loading-state">
              <div className="spinner"></div>
              <p>{t('loading')}</p>
            </div>
          ) : !farmHistoryData || farmHistoryData.timeline.length === 0 ? (
            <div className="empty-state-card" style={{ padding: 36, textAlign: 'center', background: '#fff' }}>
              <Clock size={40} style={{ color: '#94a3b8', margin: '0 auto 12px' }} />
              <h3>{t('history_no_records')}</h3>
              <p style={{ color: '#64748b', marginBottom: 16 }}>
                {t('history_no_records_desc')}
              </p>
              <button className="primary-btn inline-btn" onClick={() => navigate('/upload')}>
                <ImageIcon size={16} /> {t('upload_image')}
              </button>
            </div>
          ) : (
            <div>
              {/* Farm Summary Banner */}
              <div
                style={{
                  background: 'linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%)',
                  borderRadius: 12,
                  padding: '18px 24px',
                  marginBottom: 24,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: 16,
                }}
              >
                <div>
                  <h3 style={{ margin: '0 0 4px', fontSize: 18, color: '#0f172a' }}>
                    {farmHistoryData.farm.farm_name} {farmHistoryData.farm.field_name && `(${farmHistoryData.farm.field_name})`}
                  </h3>
                  <p style={{ margin: 0, fontSize: 13, color: '#475569' }}>
                    {t('location')}: {farmHistoryData.farm.location || t('not_specified')} • {t('area_acres')}: {farmHistoryData.farm.area ?? '—'}
                  </p>
                </div>

                <div style={{ display: 'flex', gap: 16 }}>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: 20, fontWeight: 700, color: '#16a34a' }}>{farmHistoryData.total_tests}</div>
                    <div style={{ fontSize: 12, color: '#64748b' }}>{t('history_soil_tests_count')}</div>
                  </div>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: 20, fontWeight: 700, color: '#2563eb' }}>{farmHistoryData.total_images}</div>
                    <div style={{ fontSize: 12, color: '#64748b' }}>{t('history_soil_images_count')}</div>
                  </div>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{ fontSize: 20, fontWeight: 700, color: '#7c3aed' }}>{farmHistoryData.total_analyses}</div>
                    <div style={{ fontSize: 12, color: '#64748b' }}>{t('history_ai_analyses_count')}</div>
                  </div>
                </div>
              </div>

              {/* Timeline List */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
                {farmHistoryData.timeline.map((item) => {
                  const isTest = item.type === 'soil_test';
                  return (
                    <div
                      key={item.id}
                      style={{
                        background: '#ffffff',
                        border: '1px solid #e2e8f0',
                        borderRadius: 10,
                        padding: '16px 20px',
                        display: 'flex',
                        alignItems: 'flex-start',
                        gap: 16,
                        boxShadow: '0 1px 2px rgba(0,0,0,0.04)',
                      }}
                    >
                      <div
                        style={{
                          width: 38,
                          height: 38,
                          borderRadius: 8,
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          flexShrink: 0,
                          background: isTest ? '#eff6ff' : '#f5f3ff',
                          color: isTest ? '#2563eb' : '#7c3aed',
                        }}
                      >
                        {isTest ? <TestTube size={20} /> : <Sparkles size={20} />}
                      </div>

                      <div style={{ flex: 1 }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                          <h4 style={{ margin: 0, fontSize: 15, color: '#0f172a' }}>{item.title}</h4>
                          <span style={{ fontSize: 12, color: '#64748b' }}>
                            {new Date(item.timestamp).toLocaleString()}
                          </span>
                        </div>
                        <p style={{ margin: '0 0 8px', fontSize: 13, color: '#475569' }}>{item.summary}</p>

                        {!isTest && item.details?.probabilities && (
                          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
                            {Object.entries(item.details.probabilities).map(([cName, pVal]) => (
                              <span
                                key={cName}
                                style={{
                                  fontSize: 11,
                                  background: cName === item.details.predicted_soil_type ? '#ede9fe' : '#f8fafc',
                                  color: cName === item.details.predicted_soil_type ? '#6d28d9' : '#64748b',
                                  fontWeight: cName === item.details.predicted_soil_type ? 600 : 400,
                                  padding: '2px 8px',
                                  borderRadius: 4,
                                  border: '1px solid #e2e8f0',
                                }}
                              >
                                {(() => {
                                  const key = cName.toLowerCase();
                                  const lbl = t(key);
                                  return lbl !== key ? lbl : cName.replace('_', ' ');
                                })()}: {pVal}%
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Historical Soil Degradation & Fertility Trends */}
      {activeTab === 'trends' && (
        <div>
          {!selectedFarm ? (
            <div className="empty-state-card" style={{ padding: 36, textAlign: 'center', background: '#fff', borderRadius: 12 }}>
              <MapPin size={40} style={{ color: '#94a3b8', margin: '0 auto 12px' }} />
              <h3>{t('history_trends_select_farm')}</h3>
              <p style={{ color: '#64748b', maxWidth: 500, margin: '0 auto 16px' }}>
                {t('history_trends_select_farm_desc')}
              </p>
            </div>
          ) : loadingHistory ? (
            <div className="loading-state">
              <div className="spinner"></div>
              <p>{t('loading')}</p>
            </div>
          ) : !farmHistoryData?.degradation_analysis?.has_sufficient_data ? (
            <div className="empty-state-card" style={{ padding: 36, textAlign: 'center', background: '#fff', borderRadius: 12, border: '1px solid #e2e8f0' }}>
              <Activity size={40} style={{ color: '#0ea5e9', margin: '0 auto 12px' }} />
              <h3>{t('history_trends_insufficient_title')}</h3>
              <p style={{ color: '#475569', maxWidth: 540, margin: '8px auto 18px' }}>
                {farmHistoryData?.degradation_analysis?.insufficient_message || t('history_trends_insufficient_desc')}
              </p>
              <button className="primary-btn inline-btn" onClick={() => navigate('/soil-test')}>
                <Plus size={16} /> {t('add_soil_test')}
              </button>
            </div>
          ) : (
            (() => {
              const deg = farmHistoryData.degradation_analysis;
              const paramEntries = Object.values(deg.parameters || {});
              const hasConcerns = deg.alerts && deg.alerts.length > 0;
              return (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                  {/* Status Summary Banner */}
                  <div
                    style={{
                      background: hasConcerns ? '#fff7ed' : '#f0fdf4',
                      border: `1px solid ${hasConcerns ? '#fed7aa' : '#bbf7d0'}`,
                      borderRadius: 12,
                      padding: '16px 20px',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      flexWrap: 'wrap',
                      gap: 12,
                    }}
                  >
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                        <AlertTriangle size={18} color={hasConcerns ? '#c2410c' : '#15803d'} />
                        <strong style={{ fontSize: 15, color: '#0f172a' }}>
                          {deg.status_label} ({deg.test_count} {t('history_soil_tests_count')})
                        </strong>
                      </div>
                      <p style={{ margin: 0, fontSize: 13.5, color: '#334155' }}>{deg.summary}</p>
                    </div>
                    {deg.period && (
                      <div style={{ fontSize: 12, color: '#64748b' }}>
                        {t('history_span_days')}: <strong>{deg.period.span_days}</strong>
                      </div>
                    )}
                  </div>

                  {/* Degradation Warning Alerts */}
                  {hasConcerns && (
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 12 }}>
                      {deg.alerts.map((alert) => (
                        <div
                          key={alert.code}
                          style={{
                            background: alert.severity === 'high' ? '#fef2f2' : '#fffbeb',
                            border: `1px solid ${alert.severity === 'high' ? '#fecaca' : '#fde68a'}`,
                            borderRadius: 10,
                            padding: '12px 14px',
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                            <strong style={{ fontSize: 13.5, color: alert.severity === 'high' ? '#991b1b' : '#92400e' }}>
                              {alert.title}
                            </strong>
                            <span
                              style={{
                                fontSize: 11,
                                fontWeight: 700,
                                textTransform: 'uppercase',
                                color: alert.severity === 'high' ? '#dc2626' : '#d97706',
                              }}
                            >
                              {t(`severity_${alert.severity}`) || alert.severity}
                            </span>
                          </div>
                          <p style={{ margin: 0, fontSize: 12.5, color: '#334155' }}>{alert.explanation}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Parameter Delta Grid */}
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(185px, 1fr))', gap: 12 }}>
                    {paramEntries.map((p) => {
                      const isDown = p.trend === 'decreasing';
                      const isUp = p.trend === 'increasing';
                      const badgeBg =
                        p.risk_level === 'concern'
                          ? '#fee2e2'
                          : p.risk_level === 'watch'
                          ? '#fef3c7'
                          : isUp
                          ? '#dcfce7'
                          : '#f1f5f9';
                      const badgeColor =
                        p.risk_level === 'concern'
                          ? '#b91c1c'
                          : p.risk_level === 'watch'
                          ? '#b45309'
                          : isUp
                          ? '#15803d'
                          : '#475569';
                      return (
                        <div
                          key={p.key}
                          style={{
                            background: '#ffffff',
                            border: '1px solid #e2e8f0',
                            borderRadius: 10,
                            padding: '12px 14px',
                          }}
                        >
                          <div style={{ fontSize: 12, color: '#64748b', marginBottom: 4 }}>{p.label}</div>
                          <div style={{ display: 'flex', alignItems: 'baseline', justifyContent: 'space-between', gap: 8 }}>
                            <strong style={{ fontSize: 18, color: '#0f172a' }}>
                              {p.latest_value ?? '—'} {p.unit}
                            </strong>
                            <span
                              style={{
                                display: 'inline-flex',
                                alignItems: 'center',
                                gap: 3,
                                padding: '2px 7px',
                                borderRadius: 999,
                                fontSize: 11,
                                fontWeight: 600,
                                background: badgeBg,
                                color: badgeColor,
                              }}
                            >
                              {isUp ? <TrendingUp size={12} /> : isDown ? <TrendingDown size={12} /> : <Minus size={12} />}
                              {p.delta !== null ? `${p.delta > 0 ? '+' : ''}${p.delta}` : 'N/A'}
                              {p.pct_change !== null ? ` (${p.pct_change > 0 ? '+' : ''}${p.pct_change}%)` : ''}
                            </span>
                          </div>
                          {p.earliest_value !== null && (
                            <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 4 }}>
                              {t('history_baseline_val')}: {p.earliest_value} {p.unit}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>

                  {/* Interactive Multi-Series SVG Charts */}
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: 16 }}>
                    <SoilTrendChart
                      title={t('history_chart_npk_title')}
                      subtitle={t('history_chart_npk_sub')}
                      series={deg.series}
                      metrics={[
                        { key: 'nitrogen', label: t('nitrogen'), unit: 'mg/kg', color: '#16a34a' },
                        { key: 'phosphorus', label: t('phosphorus'), unit: 'mg/kg', color: '#2563eb' },
                        { key: 'potassium', label: t('potassium'), unit: 'mg/kg', color: '#d97706' },
                      ]}
                    />
                    <SoilTrendChart
                      title={t('history_chart_ph_om_title')}
                      subtitle={t('history_chart_ph_om_sub')}
                      series={deg.series}
                      metrics={[
                        { key: 'ph', label: t('soil_ph'), unit: '', color: '#7c3aed' },
                        { key: 'organic_matter', label: t('organic_matter'), unit: '%', color: '#0d9488' },
                        { key: 'moisture', label: t('moisture'), unit: '%', color: '#0284c7' },
                      ]}
                    />
                  </div>
                </div>
              );
            })()
          )}
        </div>
      )}
    </div>
  );
}

export default SoilHistory;
