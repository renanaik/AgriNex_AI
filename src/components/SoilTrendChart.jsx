/**
 * Accessible, zero-dependency SVG Multi-Line Chart for Soil History Trends.
 * Renders chronological test series with gridlines, labeled points, and legend.
 */
function SoilTrendChart({ title, subtitle, series = [], metrics = [] }) {
  const width = 520;
  const height = 220;
  const pad = { top: 20, right: 20, bottom: 38, left: 44 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  // Filter valid points across requested metrics
  const numericValues = [];
  series.forEach((row) => {
    metrics.forEach((m) => {
      const val = row?.[m.key];
      if (typeof val === 'number' && !Number.isNaN(val)) {
        numericValues.push(val);
      }
    });
  });

  if (series.length < 2 || numericValues.length < 2) {
    return null;
  }

  let minVal = Math.min(...numericValues);
  let maxVal = Math.max(...numericValues);
  if (Math.abs(maxVal - minVal) < 1e-6) {
    minVal = Math.max(0, minVal - 1);
    maxVal = maxVal + 1;
  } else {
    const margin = (maxVal - minVal) * 0.12;
    minVal = Math.max(0, minVal - margin);
    maxVal = maxVal + margin;
  }

  const getX = (idx) => {
    if (series.length === 1) return pad.left + plotW / 2;
    return pad.left + (idx / (series.length - 1)) * plotW;
  };

  const getY = (val) => {
    const ratio = (val - minVal) / (maxVal - minVal);
    return pad.top + plotH - ratio * plotH;
  };

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((t) => {
    const v = minVal + t * (maxVal - minVal);
    return {
      y: pad.top + plotH - t * plotH,
      label: maxVal - minVal <= 15 ? v.toFixed(1) : Math.round(v).toString(),
    };
  });

  return (
    <div
      style={{
        background: '#ffffff',
        border: '1px solid #e2e8f0',
        borderRadius: 12,
        padding: '16px 18px',
      }}
    >
      <div style={{ marginBottom: 10 }}>
        <h4 style={{ margin: '0 0 2px', fontSize: 14, fontWeight: 700, color: '#0f172a' }}>{title}</h4>
        {subtitle && <p style={{ margin: 0, fontSize: 12, color: '#64748b' }}>{subtitle}</p>}
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        style={{ width: '100%', height: 'auto', display: 'block' }}
        role="img"
        aria-label={title}
      >
        {/* Horizontal Gridlines & Y-axis Labels */}
        {yTicks.map((tick, i) => (
          <g key={i}>
            <line
              x1={pad.left}
              y1={tick.y}
              x2={width - pad.right}
              y2={tick.y}
              stroke="#e2e8f0"
              strokeDasharray="3 3"
            />
            <text
              x={pad.left - 8}
              y={tick.y + 4}
              textAnchor="end"
              fontSize="10"
              fill="#64748b"
            >
              {tick.label}
            </text>
          </g>
        ))}

        {/* X-axis Baseline & Date Labels */}
        <line
          x1={pad.left}
          y1={pad.top + plotH}
          x2={width - pad.right}
          y2={pad.top + plotH}
          stroke="#cbd5e1"
        />
        {series.map((row, idx) => {
          const showLabel =
            series.length <= 6 ||
            idx === 0 ||
            idx === series.length - 1 ||
            idx === Math.floor(series.length / 2);
          if (!showLabel) return null;
          return (
            <text
              key={`${row.test_id || idx}-lbl`}
              x={getX(idx)}
              y={height - 10}
              textAnchor="middle"
              fontSize="10"
              fill="#64748b"
            >
              {row.date_label}
            </text>
          );
        })}

        {/* Lines & Data Points */}
        {metrics.map((metric) => {
          const pts = [];
          series.forEach((row, idx) => {
            const val = row?.[metric.key];
            if (typeof val === 'number' && !Number.isNaN(val)) {
              pts.push({ x: getX(idx), y: getY(val), val, date: row.date_label });
            }
          });
          if (pts.length === 0) return null;

          const pathData = pts
            .map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
            .join(' ');

          return (
            <g key={metric.key}>
              {pts.length >= 2 && (
                <path
                  d={pathData}
                  fill="none"
                  stroke={metric.color}
                  strokeWidth="2.4"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}
              {pts.map((p, idx) => (
                <g key={`${metric.key}-${idx}`}>
                  <circle cx={p.x} cy={p.y} r="4" fill={metric.color} stroke="#ffffff" strokeWidth="1.5">
                    <title>{`${metric.label} (${p.date}): ${p.val}${metric.unit ? ` ${metric.unit}` : ''}`}</title>
                  </circle>
                </g>
              ))}
            </g>
          );
        })}
      </svg>

      {/* Legend */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 14, marginTop: 8 }}>
        {metrics.map((m) => (
          <div key={m.key} style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#334155' }}>
            <span
              style={{
                width: 10,
                height: 10,
                borderRadius: '50%',
                background: m.color,
                display: 'inline-block',
              }}
            />
            <span>
              {m.label} {m.unit ? `(${m.unit})` : ''}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default SoilTrendChart;
