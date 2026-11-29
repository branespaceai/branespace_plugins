// A small hand-drawn SVG line chart of the record's recent_24h block. No chart library.
import { Show } from "solid-js";
import type { Chart } from "./model";

const WIDTH = 320, HEIGHT = 120, LEFT = 6, RIGHT = 6, TOP = 10, BOTTOM = 10;
const DAY = 24 * 60 * 60 * 1000;

export function geometry(chart: Chart, observedAt: number) {
  const end = observedAt, start = observedAt - DAY;
  const values = chart.points.map(point => point.value);
  let low = Math.min(...values), high = Math.max(...values);
  if (!(high > low)) { low -= 1; high += 1; }
  const x = (at: number) => LEFT + ((Math.min(end, Math.max(start, at)) - start) / (end - start)) * (WIDTH - LEFT - RIGHT);
  const y = (value: number) => TOP + (1 - (value - low) / (high - low)) * (HEIGHT - TOP - BOTTOM);
  const coordinates = chart.points.map(point => [x(point.time), y(point.value)] as const);
  const path = coordinates.map(([cx, cy], index) => `${index ? "L" : "M"}${cx.toFixed(1)} ${cy.toFixed(1)}`).join(" ");
  return { path, first: coordinates[0], last: coordinates[coordinates.length - 1] };
}

export function ChartView(props: { chart: Chart; observedAt: number }) {
  const shape = () => geometry(props.chart, props.observedAt);
  const unit = () => (props.chart.unit ? ` ${props.chart.unit}` : "");
  const summary = () => props.chart.summary;
  const label = () => `Last 24 hours: low ${summary().min}${unit()}, high ${summary().max}${unit()}, ${summary().count} readings`;
  return <figure class="tile-chart">
    <svg class="tile-chart__plot" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={label()} preserveAspectRatio="none">
      <line class="tile-chart__grid" x1={LEFT} x2={WIDTH - RIGHT} y1={TOP} y2={TOP} />
      <line class="tile-chart__grid" x1={LEFT} x2={WIDTH - RIGHT} y1={HEIGHT - BOTTOM} y2={HEIGHT - BOTTOM} />
      <path class="tile-chart__line" d={shape().path} />
      <circle class="tile-chart__dot" cx={shape().first[0]} cy={shape().first[1]} r="2.5" />
      <circle class="tile-chart__dot" data-last="true" cx={shape().last[0]} cy={shape().last[1]} r="3" />
    </svg>
    <figcaption>
      <dl class="tile-chart__facts">
        <div><dt>Low</dt><dd>{summary().min}{unit()}</dd></div>
        <div><dt>High</dt><dd>{summary().max}{unit()}</dd></div>
        <div><dt>First</dt><dd>{summary().first}{unit()}</dd></div>
        <div><dt>Last</dt><dd>{summary().last}{unit()}</dd></div>
      </dl>
      <p class="tile-muted">{summary().count} readings in the last 24 hours<Show when={props.chart.truncated}>, sampled to {props.chart.points.length} points</Show>.</p>
    </figcaption>
  </figure>;
}
