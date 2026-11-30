import React from 'react';
import {
  ScatterChart,
  Scatter,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import { Sliders, ShieldAlert, AlertCircle } from 'lucide-react';
import { EmptyState } from '@/components/ui/EmptyState';

export interface ScatterPoint {
  id: string;
  amount: number;
  riskScore: number;
  user: string;
  country: string;
  riskLevel: string;
}

interface FraudScatterPlotProps {
  points?: ScatterPoint[];
  isLoading?: boolean;
  error?: string | null;
}

const riskLevelColors: Record<string, string> = {
  LOW: '#10B981',
  MEDIUM: '#F59E0B',
  HIGH: '#EA580C',
  CRITICAL: '#DC2626',
  UNKNOWN: '#6B7280',
};

function isValidPoint(p: unknown): p is ScatterPoint {
  if (!p || typeof p !== 'object') return false;
  const o = p as Record<string, unknown>;
  return (
    typeof o.id === 'string' &&
    typeof o.amount === 'number' &&
    Number.isFinite(o.amount) &&
    typeof o.riskScore === 'number' &&
    Number.isFinite(o.riskScore) &&
    o.riskScore >= 0 &&
    o.riskScore <= 1 &&
    typeof o.user === 'string' &&
    typeof o.country === 'string' &&
    typeof o.riskLevel === 'string'
  );
}

export function FraudScatterPlot({ points, isLoading = false, error = null }: FraudScatterPlotProps) {
  const validPoints = (points ?? []).filter(isValidPoint);

  if (isLoading) {
    return (
      <div
        aria-label="Cargando gráfico de dispersión"
        className="bg-[#141618] border border-[#23272B] rounded-xl p-5 flex flex-col h-full shadow-sm animate-pulse"
      >
        <div className="h-4 bg-[#23272B] rounded w-1/3 mb-4" />
        <div className="w-full h-[280px] bg-[#1F2328] rounded-lg" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-[#141618] border border-[#23272B] rounded-xl p-5 flex flex-col h-full shadow-sm">
        <EmptyState
          title="No se pudo cargar la dispersión de señales"
          description={error}
          icon={<AlertCircle className="w-6 h-6" aria-hidden="true" />}
        />
      </div>
    );
  }

  if (validPoints.length === 0) {
    return (
      <div className="bg-[#141618] border border-[#23272B] rounded-xl p-5 flex flex-col h-full shadow-sm">
        <EmptyState
          title="Sin datos de dispersión"
          description="No hay transacciones válidas para representar. Cuando exista una fuente de datos real, los puntos se mostrarán aquí."
          icon={<Sliders className="w-6 h-6" aria-hidden="true" />}
        />
      </div>
    );
  }

  const getPointColor = (riskLevel: string) => {
    return riskLevelColors[riskLevel] ?? riskLevelColors.UNKNOWN;
  };

  const CustomTooltip = ({ active, payload }: any) => {
    if (active && payload && payload.length) {
      const data = payload[0].payload as ScatterPoint;
      return (
        <div className="bg-[#141618] border border-[#2D3239] rounded-lg p-3 shadow-xl text-xs font-mono">
          <div className="flex items-center justify-between gap-4 mb-2">
            <span className="font-bold text-[#F3F4F6]">{data.id}</span>
            <span
              className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                data.riskLevel === 'CRITICAL' || data.riskLevel === 'HIGH'
                  ? 'bg-red-500/20 text-red-400'
                  : 'bg-emerald-500/20 text-emerald-400'
              }`}
            >
              {data.riskLevel}
            </span>
          </div>
          <div className="text-[#9CA3AF] space-y-1">
            <div>Monto: <span className="text-[#F3F4F6] font-semibold">${data.amount.toLocaleString()} USD</span></div>
            <div>Score de Riesgo: <span className="text-[#F3F4F6] font-semibold">{data.riskScore.toFixed(2)}</span></div>
            <div>Nivel: <span className="text-[#F3F4F6]">{data.riskLevel}</span></div>
            <div>Usuario: <span className="text-[#F3F4F6]">{data.user}</span> ({data.country})</div>
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <div className="bg-[#141618] border border-[#23272B] rounded-xl p-5 flex flex-col h-full shadow-sm">
      {/* Cabecera técnica */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4 pb-3 border-b border-[#1F2328]">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-semibold tracking-wider text-[#F3F4F6] uppercase font-mono">
              Signal Scatter: Monto vs. Score de Riesgo
            </h2>
            <span className="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-mono bg-amber-500/10 text-amber-400 border border-amber-500/20"
              title="Se renderiza únicamente con datos reales proporcionados por el padre"
            >
              Datos reales requeridos
            </span>
          </div>
          <p className="text-xs text-[#8A929B] mt-0.5 font-mono">
            Dispersión bidimensional. Los puntos se colorean por el nivel de riesgo del backend.
          </p>
        </div>

        {/* Control de filtro por score (no es un clasificador de riesgo) */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-[#1B1E22] px-3 py-1.5 rounded-lg border border-[#282E35]">
            <Sliders className="w-3.5 h-3.5 text-[#8A929B]" />
            <span className="text-[11px] font-mono text-[#8A929B]">Filtro Score:</span>
          </div>
          <button
            type="button"
            className="px-2.5 py-1.5 rounded-lg text-xs font-mono font-medium border bg-[#1B1E22] text-[#9CA3AF] border-[#282E35]"
            disabled
            title="Disponible cuando exista una fuente de datos real"
          >
            <ShieldAlert className="w-3.5 h-3.5" />
            <span className="ml-1">Sin datos</span>
          </button>
        </div>
      </div>

      {/* Gráfico Scatter */}
      <div className="w-full h-[280px]">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 10, right: 20, bottom: 20, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#23272B" />
            <XAxis
              type="number"
              dataKey="amount"
              name="Monto"
              unit="$"
              stroke="#606770"
              tick={{ fill: '#808893', fontSize: 11, fontFamily: 'monospace' }}
              axisLine={{ stroke: '#2A3038' }}
              tickLine={{ stroke: '#2A3038' }}
            />
            <YAxis
              type="number"
              dataKey="riskScore"
              name="Score de Riesgo"
              domain={[0, 1]}
              stroke="#606770"
              tick={{ fill: '#808893', fontSize: 11, fontFamily: 'monospace' }}
              axisLine={{ stroke: '#2A3038' }}
              tickLine={{ stroke: '#2A3038' }}
            />
            <Tooltip content={<CustomTooltip />} />
            <Scatter name="Transacciones" data={validPoints}>
              {validPoints.map((entry, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={getPointColor(entry.riskLevel)}
                  opacity={0.85}
                />
              ))}
            </Scatter>
          </ScatterChart>
        </ResponsiveContainer>
      </div>

      {/* Leyenda técnica inferior */}
      <div className="pt-3 border-t border-[#1F2328] flex flex-wrap items-center justify-between text-xs font-mono text-[#808893] gap-2">
        <div className="flex items-center gap-4">
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-emerald-400" />
            <span>Bajo</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-amber-400" />
            <span>Medio</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-orange-400" />
            <span>Alto</span>
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-red-400" />
            <span>Crítico</span>
          </span>
        </div>
        <div>
          <span>Puntos válidos: <strong>{validPoints.length}</strong></span>
        </div>
      </div>
    </div>
  );
}