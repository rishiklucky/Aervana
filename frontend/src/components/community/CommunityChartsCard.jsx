import { BarChart3 } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import Button from '../common/Button';
import Card from '../common/Card';

/** Weekly and monthly activity analytics chart grounded in completed actions and logs. */
export default function CommunityChartsCard({ chartWindow, onChangeWindow, loading, hasOverview, chartData }) {
  return (
    <Card className="space-y-md">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-sm">
        <div className="flex items-center gap-sm">
          <BarChart3 className="w-5 h-5 text-secondary shrink-0" aria-hidden="true" />
          <div>
            <h2 className="font-headline text-headline-sm text-primary">
              Weekly & Monthly Activity Analytics
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Tracked directly from your completed daily plan items and logged sustainable habits
            </p>
          </div>
        </div>
        <div className="flex items-center gap-xs" role="group" aria-label="Chart time range">
          <Button
            type="button"
            size="sm"
            aria-pressed={chartWindow === 'weekly'}
            variant={chartWindow === 'weekly' ? 'primary' : 'secondary'}
            onClick={() => onChangeWindow('weekly')}
          >
            Weekly (7 Days)
          </Button>
          <Button
            type="button"
            size="sm"
            aria-pressed={chartWindow === 'monthly'}
            variant={chartWindow === 'monthly' ? 'primary' : 'secondary'}
            onClick={() => onChangeWindow('monthly')}
          >
            Monthly (4 Weeks)
          </Button>
        </div>
      </div>

      <figure
        className="w-full h-60 min-w-0 m-0"
        aria-label={`${chartWindow === 'weekly' ? 'Weekly' : 'Monthly'} sustainable activity analytics bar chart`}
      >
        <figcaption className="sr-only">
          {`Showing ${chartData.length} periods comparing completed plan actions, sustainable check-ins, and verified CO2e savings.`}
        </figcaption>
        {loading && !hasOverview ? (
          <div className="h-full flex items-center justify-center font-body text-body-sm text-on-surface-variant">
            Loading progress chart...
          </div>
        ) : (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 8, right: 8, left: 0, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E6EAE6" vertical={false} />
              <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#47524E' }} />
              <YAxis tick={{ fontSize: 11, fill: '#47524E' }} width={34} />
              <Tooltip />
              <Bar dataKey="completed_actions" name="Completed Plan Actions" fill="#123C32" radius={[4, 4, 0, 0]} />
              <Bar dataKey="activity_checkins" name="Sustainable Check-ins" fill="#1E6F56" radius={[4, 4, 0, 0]} />
              <Bar dataKey="co2_saved_kg" name="Verified CO₂e Saved (kg)" fill="#8AB09E" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        )}
      </figure>
    </Card>
  );
}
