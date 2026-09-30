import { useEffect, useMemo, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import { formatShortDateTime, parseApiDate } from '../format'

export type ChartPoint = { t: string; value: number | null }
export type ChartMarker = { t: string; label: string; detail: string; href?: string }

type Props = {
  title: string
  description?: string
  points: ChartPoint[]
  stepSeconds: number
  format: (value: number) => string
  threshold?: { value: number; label: string }
  markers?: ChartMarker[]
  /** Fix the lower bound instead of starting at zero, for percentages near 100. */
  floor?: 'zero' | 'fit'
  ceiling?: number
}

const HEIGHT = 190
const PAD = { top: 22, right: 14, bottom: 26, left: 52 }

function niceStep(range: number, count: number) {
  const raw = range / count
  const power = 10 ** Math.floor(Math.log10(raw))
  const unit = raw / power
  return (unit <= 1 ? 1 : unit <= 2 ? 2 : unit <= 2.5 ? 2.5 : unit <= 5 ? 5 : 10) * power
}

function scaleFor(values: number[], threshold: number | undefined, floor: 'zero' | 'fit', ceiling?: number) {
  const all = threshold === undefined ? values : [...values, threshold]
  const dataMin = Math.min(...all)
  const dataMax = Math.max(...all)
  // 'fit' leaves headroom below the lowest value so a dip never sits on the axis.
  let low = floor === 'zero' ? 0 : Math.max(0, dataMin - Math.max(dataMax - dataMin, 0.5) * 0.5)
  let high = dataMax + (dataMax - low) * 0.08
  if (ceiling !== undefined) high = Math.min(high, ceiling)
  if (high <= low) high = low + 1
  const step = niceStep(high - low, 4)
  low = Math.floor(low / step) * step
  high = Math.ceil(high / step) * step
  if (ceiling !== undefined) high = Math.min(high, ceiling)
  const ticks: number[] = []
  for (let value = low; value <= high + step / 1000; value += step) ticks.push(Number(value.toFixed(6)))
  return { low, high, ticks }
}

function timeLabel(date: Date, spanHours: number) {
  return spanHours > 24
    ? date.toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
    : date.toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
}

export function TimeSeriesChart({ title, description, points, stepSeconds, format, threshold, markers = [], floor = 'zero', ceiling }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(640)
  const [active, setActive] = useState<number | null>(null)

  useEffect(() => {
    const element = wrapRef.current
    if (!element || typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(260, Math.round(entry.contentRect.width))))
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  const values = points.flatMap((point) => (point.value === null ? [] : [point.value]))
  let latestIndex = -1
  points.forEach((point, index) => { if (point.value !== null) latestIndex = index })
  const geometry = useMemo(() => {
    if (!values.length || !points.length) return null
    const { low, high, ticks } = scaleFor(values, threshold?.value, floor, ceiling)
    const start = parseApiDate(points[0].t).getTime()
    const end = parseApiDate(points[points.length - 1].t).getTime() + stepSeconds * 1000
    const plotWidth = width - PAD.left - PAD.right
    const plotHeight = HEIGHT - PAD.top - PAD.bottom
    const x = (time: number) => PAD.left + ((time - start) / (end - start)) * plotWidth
    const y = (value: number) => PAD.top + (1 - (Math.min(Math.max(value, low), high) - low) / (high - low || 1)) * plotHeight
    // Each bucket's value is drawn at the middle of its time step.
    const px = points.map((point) => x(parseApiDate(point.t).getTime() + (stepSeconds * 1000) / 2))
    const segments: number[][] = []
    let current: number[] = []
    points.forEach((point, index) => {
      if (point.value === null) {
        if (current.length) segments.push(current)
        current = []
      } else current.push(index)
    })
    if (current.length) segments.push(current)
    const spanHours = (end - start) / 3_600_000
    const tickCount = Math.min(5, Math.max(2, Math.floor(plotWidth / 120)))
    const xTicks = Array.from({ length: tickCount }, (_, index) => start + ((end - start) * index) / (tickCount - 1))
    return { low, high, ticks, x, y, px, segments, spanHours, xTicks, start, end, plotHeight }
  }, [values.length, points, threshold?.value, floor, ceiling, width, stepSeconds]) // eslint-disable-line react-hooks/exhaustive-deps

  const latest = latestIndex >= 0 ? points[latestIndex].value : null
  const headingId = `chart-${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}`

  if (!geometry) {
    return (
      <figure className="chart-card" aria-labelledby={headingId}>
        <figcaption className="chart-card__head"><div><h3 id={headingId}>{title}</h3>{description && <p>{description}</p>}</div></figcaption>
        <div className="chart-card__empty">No data in this time range</div>
      </figure>
    )
  }
  const { ticks, x, y, px, segments, spanHours, xTicks, start, end } = geometry
  const baseline = y(geometry.low)

  function nearest(clientX: number, rect: DOMRect) {
    const offset = ((clientX - rect.left) / rect.width) * width
    let best: number | null = null
    let distance = Infinity
    px.forEach((position, index) => {
      if (points[index].value === null) return
      const gap = Math.abs(position - offset)
      if (gap < distance) { distance = gap; best = index }
    })
    return best
  }

  function onPointerMove(event: PointerEvent<SVGRectElement>) {
    setActive(nearest(event.clientX, event.currentTarget.ownerSVGElement!.getBoundingClientRect()))
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const filled = points.flatMap((point, index) => (point.value === null ? [] : [index]))
    if (!filled.length) return
    const position = active === null ? filled.length - 1 : filled.indexOf(active)
    const next = { ArrowLeft: position - 1, ArrowRight: position + 1, Home: 0, End: filled.length - 1 }[event.key]
    if (event.key === 'Escape') { setActive(null); return }
    if (next === undefined) return
    event.preventDefault()
    setActive(filled[Math.min(Math.max(next, 0), filled.length - 1)])
  }

  const activePoint = active === null ? null : points[active]
  const activeMarkers = activePoint
    ? markers.filter((marker) => {
      const time = parseApiDate(marker.t).getTime()
      const bucket = parseApiDate(activePoint.t).getTime()
      return time >= bucket && time < bucket + stepSeconds * 1000
    })
    : []
  const readout = activePoint && activePoint.value !== null ? `${format(activePoint.value)} at ${formatShortDateTime(activePoint.t)}` : ''
  const visibleMarkers = markers.filter((marker) => {
    const time = parseApiDate(marker.t).getTime()
    return time >= start && time <= end
  })

  return (
    <figure className="chart-card" aria-labelledby={headingId}>
      <figcaption className="chart-card__head">
        <div><h3 id={headingId}>{title}</h3>{description && <p>{description}</p>}</div>
        <strong className="chart-card__value">{latest === null ? '—' : format(latest)}</strong>
      </figcaption>
      <div
        ref={wrapRef}
        className="chart"
        tabIndex={0}
        role="group"
        aria-label={`${title} chart. Latest ${latest === null ? 'no data' : format(latest)}. Use the arrow keys to read values.`}
        onKeyDown={onKeyDown}
        onBlur={() => setActive(null)}
      >
        <svg width={width} height={HEIGHT} viewBox={`0 0 ${width} ${HEIGHT}`} aria-hidden="true">
          {ticks.map((tick) => (
            <g key={tick}>
              <line className="chart__grid" x1={PAD.left} x2={width - PAD.right} y1={y(tick)} y2={y(tick)} />
              <text className="chart__tick" x={PAD.left - 8} y={y(tick)} dy="0.32em" textAnchor="end">{format(tick)}</text>
            </g>
          ))}
          {xTicks.map((time, index) => (
            <text key={time} className="chart__tick" x={x(time)} y={HEIGHT - 8} textAnchor={index === 0 ? 'start' : index === xTicks.length - 1 ? 'end' : 'middle'}>
              {timeLabel(new Date(time), spanHours)}
            </text>
          ))}
          {threshold && (
            <g className="chart__threshold">
              <line x1={PAD.left} x2={width - PAD.right} y1={y(threshold.value)} y2={y(threshold.value)} />
              <text x={PAD.left + 6} y={y(threshold.value) - 5}>{threshold.label}</text>
            </g>
          )}
          {segments.map((segment) => (
            <g key={segment[0]}>
              {segment.length > 1 && (
                <>
                  <path className="chart__area" d={`M${px[segment[0]]},${baseline} ${segment.map((index) => `L${px[index]},${y(points[index].value!)}`).join(' ')} L${px[segment.at(-1)!]},${baseline} Z`} />
                  <path className="chart__line" d={segment.map((index, position) => `${position ? 'L' : 'M'}${px[index]},${y(points[index].value!)}`).join(' ')} />
                </>
              )}
              {segment.length === 1 && <circle className="chart__dot" cx={px[segment[0]]} cy={y(points[segment[0]].value!)} r={4} />}
            </g>
          ))}
          {visibleMarkers.map((marker) => {
            const position = x(parseApiDate(marker.t).getTime())
            // Near the right edge the label turns inward so it never leaves the chart.
            const inward = position > width - PAD.right - 60
            return (
              <g key={marker.t + marker.label} className="chart__marker">
                <line x1={position} x2={position} y1={PAD.top - 6} y2={baseline} />
                <text x={inward ? position - 4 : position + 4} y={PAD.top - 9} textAnchor={inward ? 'end' : 'start'}>{marker.label}</text>
              </g>
            )
          })}
          {latestIndex >= 0 && <circle className="chart__dot" cx={px[latestIndex]} cy={y(points[latestIndex].value!)} r={4} />}
          {activePoint && activePoint.value !== null && (
            <g className="chart__crosshair">
              <line x1={px[active!]} x2={px[active!]} y1={PAD.top} y2={baseline} />
              <circle cx={px[active!]} cy={y(activePoint.value)} r={5} />
            </g>
          )}
          <rect className="chart__hit" x={PAD.left} y={0} width={width - PAD.left - PAD.right} height={HEIGHT} onPointerMove={onPointerMove} onPointerLeave={() => setActive(null)} />
        </svg>
        {activePoint && activePoint.value !== null && (
          <div className="chart__tooltip" style={{ left: Math.min(Math.max(px[active!], 80), width - 80), top: Math.max(y(activePoint.value) - 12, 8) }} role="presentation">
            <strong>{format(activePoint.value)}</strong>
            <span>{formatShortDateTime(activePoint.t)}</span>
            {activeMarkers.map((marker) => <span key={marker.t} className="chart__tooltip-marker">{marker.detail}</span>)}
          </div>
        )}
        <span className="sr-only" aria-live="polite">{readout}</span>
      </div>
    </figure>
  )
}

/** A compact trend line for tables; the numbers it summarizes sit in neighbouring columns. */
export function Sparkline({ values, label }: { values: (number | null)[]; label: string }) {
  const filled = values.flatMap((value, index) => (value === null ? [] : [[index, value] as const]))
  if (filled.length < 2) return <span className="muted small">No trend yet</span>
  const width = 96
  const height = 26
  const max = Math.max(...filled.map(([, value]) => value))
  const min = Math.min(...filled.map(([, value]) => value))
  const x = (index: number) => 3 + (index / (values.length - 1)) * (width - 6)
  const y = (value: number) => 3 + (1 - (value - min) / (max - min || 1)) * (height - 6)
  const path = filled.map(([index, value], position) => `${position ? 'L' : 'M'}${x(index)},${y(value)}`).join(' ')
  const [lastIndex, lastValue] = filled.at(-1)!
  return (
    <svg className="sparkline" width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
      <path d={path} />
      <circle cx={x(lastIndex)} cy={y(lastValue)} r={3} />
    </svg>
  )
}
