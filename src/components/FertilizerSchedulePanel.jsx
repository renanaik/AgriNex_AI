import { useState } from 'react';
import { Calculator, AlertCircle, Calendar, Sprout } from 'lucide-react';
import api from '../api/axios';
import { useLanguage } from '../context/useLanguage';

const CROP_OPTIONS = [
  { value: 'Wheat (ઘઉં)', labelKey: 'crop_wheat' },
  { value: 'Cotton (કપાસ)', labelKey: 'crop_cotton' },
  { value: 'Groundnut (મગફળી)', labelKey: 'crop_groundnut' },
  { value: 'Chickpea / Gram (ચણા)', labelKey: 'crop_chickpea' },
  { value: 'Pearl Millet / Bajra (બાજરી)', labelKey: 'crop_pearl_millet' },
  { value: 'Mustard (રાયડો)', labelKey: 'crop_mustard' },
  { value: 'Paddy / Rice (ડાંગર)', labelKey: 'crop_paddy' },
  { value: 'Maize (મકાઈ)', labelKey: 'crop_maize' },
];

const getCropDisplayLabel = (cropVal, t) => {
  const match = CROP_OPTIONS.find((opt) => opt.value === cropVal);
  return match ? t(match.labelKey) : cropVal;
};

/**
 * Interactive Quantitative Fertilizer Dosage & Stage-Wise Schedule panel.
 * Displays precomputed schedule or recalculates interactively via POST /api/advisory/fertilizer-plan.
 */
function FertilizerSchedulePanel({
  initialSchedule,
  soilTest,
  soilTestId,
  farmId,
  defaultAreaAcres,
  defaultCrop,
  soilType,
  irrigationAvailable,
  compact = false,
}) {
  const { t } = useLanguage();
  const [overrideSchedule, setOverrideSchedule] = useState(null);
  const [cropOverride, setCropOverride] = useState(null);
  const [areaOverride, setAreaOverride] = useState(null);
  const [calculating, setCalculating] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const scheduleData = overrideSchedule || initialSchedule || null;
  const cropName =
    cropOverride !== null
      ? cropOverride
      : defaultCrop || initialSchedule?.crop_reference || CROP_OPTIONS[0].value;
  const areaAcres =
    areaOverride !== null
      ? areaOverride
      : defaultAreaAcres !== undefined && defaultAreaAcres !== null
      ? String(defaultAreaAcres)
      : '';

  const handleRecalculate = async (e) => {
    if (e) e.preventDefault();
    setCalculating(true);
    setErrorMsg('');
    try {
      const payload = {
        farm_id: farmId ? Number(farmId) : undefined,
        soil_test_id: soilTestId ? Number(soilTestId) : undefined,
        crop_name: cropName || undefined,
        area_acres: areaAcres ? Number(areaAcres) : undefined,
        soil_type: soilType || undefined,
        irrigation_available: irrigationAvailable || undefined,
        nitrogen: soilTest?.nitrogen,
        phosphorus: soilTest?.phosphorus,
        potassium: soilTest?.potassium,
        ph: soilTest?.ph,
        organic_matter: soilTest?.organic_matter,
      };
      const res = await api.post('/api/advisory/fertilizer-plan', payload);
      setOverrideSchedule(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || t('error_occurred'));
    } finally {
      setCalculating(false);
    }
  };

  if (!scheduleData && !soilTest && !soilTestId) {
    return null;
  }

  return (
    <div
      className="card"
      style={{
        marginTop: compact ? 16 : 0,
        marginBottom: 20,
        border: '1px solid #d1fae5',
        background: '#ffffff',
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 12,
          borderBottom: '1px solid #e2e8f0',
          paddingBottom: 12,
          marginBottom: 14,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <div
            style={{
              width: 36,
              height: 36,
              borderRadius: 10,
              background: '#ecfdf5',
              color: '#059669',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Calculator size={18} />
          </div>
          <div>
            <h3 style={{ margin: 0, fontSize: 16, color: '#0f172a' }}>{t('fert_title')}</h3>
            <p style={{ margin: '2px 0 0', fontSize: 12.5, color: '#64748b' }}>{t('fert_subtitle')}</p>
          </div>
        </div>

        {/* Interactive Crop & Area Recalculator */}
        <form
          onSubmit={handleRecalculate}
          style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}
        >
          <select
            className="form-control"
            value={cropName}
            onChange={(e) => setCropOverride(e.target.value)}
            aria-label={t('fert_select_crop')}
            style={{ minWidth: 180, padding: '6px 10px', fontSize: 13 }}
          >
            {CROP_OPTIONS.map((c) => (
              <option key={c.value} value={c.value}>
                {t(c.labelKey)}
              </option>
            ))}
          </select>
          <input
            type="number"
            step="0.1"
            min="0.1"
            max="10000"
            className="form-control"
            placeholder={t('fert_area_placeholder')}
            value={areaAcres}
            onChange={(e) => setAreaOverride(e.target.value)}
            style={{ width: 125, padding: '6px 10px', fontSize: 13 }}
          />
          <button
            type="submit"
            className="secondary-btn"
            disabled={calculating}
            style={{ padding: '6px 12px', fontSize: 13 }}
          >
            <Sprout size={14} /> {calculating ? t('loading') : t('fert_recalculate')}
          </button>
        </form>
      </div>

      {errorMsg && (
        <div
          style={{
            background: '#fef2f2',
            border: '1px solid #fecaca',
            borderRadius: 8,
            padding: '10px 12px',
            color: '#b91c1c',
            fontSize: 13,
            marginBottom: 12,
          }}
        >
          {errorMsg}
        </div>
      )}

      {!scheduleData ? (
        <div style={{ fontSize: 13, color: '#64748b' }}>{t('fert_click_to_compute')}</div>
      ) : !scheduleData.ready ? (
        <div
          style={{
            background: '#fffbeb',
            border: '1px solid #fde68a',
            borderRadius: 10,
            padding: '12px 14px',
            display: 'flex',
            gap: 10,
            alignItems: 'flex-start',
          }}
        >
          <AlertCircle size={18} color="#d97706" style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            <strong style={{ fontSize: 13.5, color: '#92400e', display: 'block', marginBottom: 4 }}>
              {t('fert_missing_title')}
            </strong>
            <p style={{ margin: 0, fontSize: 13, color: '#78350f' }}>{scheduleData.message}</p>
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {/* Per-Acre & Total Field Summary */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))', gap: 10 }}>
            <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 10, padding: '10px 12px' }}>
              <div style={{ fontSize: 11.5, color: '#64748b' }}>{t('fert_urea_label')}</div>
              <strong style={{ fontSize: 16, color: '#0f172a' }}>
                {scheduleData.products_per_acre.urea_kg_acre} {t('fert_unit_kg_acre')}
              </strong>
              <div style={{ fontSize: 11.5, color: '#64748b' }}>
                ({scheduleData.products_per_hectare.urea_kg_ha} {t('fert_unit_kg_ha')})
              </div>
            </div>
            <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 10, padding: '10px 12px' }}>
              <div style={{ fontSize: 11.5, color: '#64748b' }}>{t('fert_dap_label')}</div>
              <strong style={{ fontSize: 16, color: '#0f172a' }}>
                {scheduleData.products_per_acre.dap_kg_acre} {t('fert_unit_kg_acre')}
              </strong>
              <div style={{ fontSize: 11.5, color: '#64748b' }}>
                ({scheduleData.products_per_hectare.dap_kg_ha} {t('fert_unit_kg_ha')})
              </div>
            </div>
            <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 10, padding: '10px 12px' }}>
              <div style={{ fontSize: 11.5, color: '#64748b' }}>{t('fert_mop_label')}</div>
              <strong style={{ fontSize: 16, color: '#0f172a' }}>
                {scheduleData.products_per_acre.mop_kg_acre} {t('fert_unit_kg_acre')}
              </strong>
              <div style={{ fontSize: 11.5, color: '#64748b' }}>
                ({scheduleData.products_per_hectare.mop_kg_ha} {t('fert_unit_kg_ha')})
              </div>
            </div>
            <div style={{ background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 10, padding: '10px 12px' }}>
              <div style={{ fontSize: 11.5, color: '#166534' }}>{t('fert_fym_label')}</div>
              <strong style={{ fontSize: 16, color: '#14532d' }}>
                {scheduleData.products_per_acre.fym_tonnes_acre} {t('fert_unit_t_acre')}
              </strong>
              <div style={{ fontSize: 11.5, color: '#15803d' }}>
                ({scheduleData.products_per_hectare.fym_tonnes_ha} {t('fert_unit_t_ha')})
              </div>
            </div>
          </div>

          {/* Whole-Farm Bags Banner (or missing area prompt) */}
          {scheduleData.total_for_farm ? (
            <div
              style={{
                background: '#eff6ff',
                border: '1px solid #bfdbfe',
                borderRadius: 10,
                padding: '10px 14px',
                fontSize: 13,
                color: '#1e3a8a',
              }}
            >
              <strong>
                {t('fert_total_field')} ({scheduleData.total_for_farm.area_acres} {t('fert_unit_acres')} / {scheduleData.total_for_farm.area_hectares} {t('fert_unit_ha')}):
              </strong>{' '}
              {t('fert_urea_short')}: <strong>{scheduleData.total_for_farm.urea_kg} {t('unit_kg')}</strong> ({scheduleData.total_for_farm.urea_50kg_bags} {t('fert_unit_bags')}) •{' '}
              {t('fert_dap_short')}: <strong>{scheduleData.total_for_farm.dap_kg} {t('unit_kg')}</strong> ({scheduleData.total_for_farm.dap_50kg_bags} {t('fert_unit_bags')}) •{' '}
              {t('fert_mop_short')}: <strong>{scheduleData.total_for_farm.mop_kg} {t('unit_kg')}</strong> ({scheduleData.total_for_farm.mop_50kg_bags} {t('fert_unit_bags')}) •{' '}
              {t('fert_fym_short')}: <strong>{scheduleData.total_for_farm.fym_tonnes} {t('fert_unit_tonnes')}</strong>
            </div>
          ) : (
            <div
              style={{
                background: '#fff7ed',
                border: '1px solid #fed7aa',
                borderRadius: 8,
                padding: '8px 12px',
                fontSize: 12.5,
                color: '#9a3412',
              }}
            >
              {t('fert_area_missing_prompt')}
            </div>
          )}

          {/* Stage-wise Split Schedule */}
          <div>
            <h4 style={{ margin: '0 0 8px', fontSize: 14, color: '#0f172a', display: 'flex', alignItems: 'center', gap: 6 }}>
              <Calendar size={15} color="#059669" /> {t('fert_stage_schedule')} ({getCropDisplayLabel(scheduleData.crop_reference, t)})
            </h4>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10 }}>
              {scheduleData.application_schedule.map((st, idx) => (
                <div
                  key={idx}
                  style={{
                    border: '1px solid #e2e8f0',
                    borderRadius: 10,
                    padding: '10px 12px',
                    background: '#fafafa',
                  }}
                >
                  <strong style={{ fontSize: 13, color: '#0f172a', display: 'block', marginBottom: 4 }}>
                    {st.stage}
                  </strong>
                  <div style={{ fontSize: 12, color: '#475569', marginBottom: 6 }}>{st.timing}</div>
                  <div style={{ fontSize: 12.5, fontWeight: 600, color: '#065f46', marginBottom: 6 }}>
                    {t('fert_urea_short')}: {st.per_acre.urea_kg} {t('unit_kg')} • {t('fert_dap_short')}: {st.per_acre.dap_kg} {t('unit_kg')} • {t('fert_mop_short')}: {st.per_acre.mop_kg} {t('unit_kg')}
                    {st.per_acre.fym_tonnes > 0 ? ` • ${t('fert_fym_short')}: ${st.per_acre.fym_tonnes} ${t('fert_unit_tonnes')}` : ''}
                  </div>
                  <div style={{ fontSize: 11.5, color: '#64748b' }}>{st.guidance}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Amendments & Caveats */}
          {scheduleData.amendments && scheduleData.amendments.length > 0 && (
            <div style={{ fontSize: 12.5, color: '#334155', background: '#f8fafc', padding: '10px 12px', borderRadius: 8 }}>
              <strong>{t('fert_amendments_title')}:</strong>
              <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                {scheduleData.amendments.map((am, i) => (
                  <li key={i} style={{ marginBottom: 4 }}>
                    <strong>{am.name}</strong> ({am.status}) — {am.rationale}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Mandatory Scientific Limitation & KVK Disclaimer */}
          <div
            style={{
              background: '#fefce8',
              border: '1px solid #fde047',
              borderRadius: 8,
              padding: '10px 12px',
              fontSize: 12,
              color: '#713f12',
            }}
          >
            <strong>{t('fert_disclaimer_label')}:</strong> {scheduleData.disclaimer}
          </div>
        </div>
      )}
    </div>
  );
}

export default FertilizerSchedulePanel;
