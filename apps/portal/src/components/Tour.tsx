import { ArrowLeft, ArrowRight, Check, Compass, X } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { navigate } from '../router'
import type { TourStep } from '../tour'

type Box = { top: number; left: number; width: number; height: number }

const PAD = 6
const GAP = 14
const MARGIN = 16
// A page can take a moment to render its target after navigation; give up and center after this.
const SEARCH_MS = 2000

function visibleTarget(id: string | undefined): HTMLElement | null {
  if (!id) return null
  const element = document.querySelector<HTMLElement>(`[data-tour="${id}"]`)
  if (!element) return null
  const rect = element.getBoundingClientRect()
  // The mobile sidebar is moved off screen rather than removed, so check it is really in view.
  const onScreen = rect.width > 0 && rect.height > 0 && rect.right > 0 && rect.left < window.innerWidth
  return onScreen ? element : null
}

function boxOf(element: HTMLElement): Box {
  const rect = element.getBoundingClientRect()
  return { top: rect.top - PAD, left: rect.left - PAD, width: rect.width + PAD * 2, height: rect.height + PAD * 2 }
}

/** Beside the target if there is room (right, below, above, left), else centered; always on screen. */
function placeCard(box: Box | null, width: number, height: number) {
  const vw = window.innerWidth
  const vh = window.innerHeight
  const clamp = (value: number, max: number) => Math.max(MARGIN, Math.min(value, max - MARGIN))
  if (!box) return { top: clamp((vh - height) / 2, vh - height), left: clamp((vw - width) / 2, vw - width) }
  const spots = [
    { fits: box.left + box.width + GAP + width <= vw - MARGIN, top: box.top, left: box.left + box.width + GAP },
    { fits: box.top + box.height + GAP + height <= vh - MARGIN, top: box.top + box.height + GAP, left: box.left },
    { fits: box.top - GAP - height >= MARGIN, top: box.top - GAP - height, left: box.left },
    { fits: box.left - GAP - width >= MARGIN, top: box.top, left: box.left - GAP - width },
  ]
  const spot = spots.find((item) => item.fits)
  if (!spot) return { top: clamp(vh - height - MARGIN, vh - height), left: clamp((vw - width) / 2, vw - width) }
  return { top: clamp(spot.top, vh - height), left: clamp(spot.left, vw - width) }
}

export function Tour({ steps, onClose }: { steps: TourStep[]; onClose: (completed: boolean) => void }) {
  const [index, setIndex] = useState(0)
  const [box, setBox] = useState<Box | null>(null)
  const [position, setPosition] = useState<{ top: number; left: number } | null>(null)
  const [viewport, setViewport] = useState(0)
  const cardRef = useRef<HTMLDivElement>(null)
  const titleRef = useRef<HTMLHeadingElement>(null)
  const targetRef = useRef<HTMLElement | null>(null)
  const closeRef = useRef(onClose)
  useEffect(() => { closeRef.current = onClose }, [onClose])

  const step = steps[index]
  const last = index === steps.length - 1
  const next = useCallback(() => (last ? closeRef.current(true) : setIndex((value) => value + 1)), [last])
  const back = useCallback(() => setIndex((value) => Math.max(0, value - 1)), [])

  // Open the step's page, then wait for its target to appear.
  useEffect(() => {
    if (step.route) navigate(step.route)
    targetRef.current = null
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setBox(null)
    if (!step.target) return
    const started = Date.now()
    const timer = window.setInterval(() => {
      const element = visibleTarget(step.target)
      if (element) {
        targetRef.current = element
        element.scrollIntoView?.({ block: 'nearest' })
        setBox(boxOf(element))
      }
      if (element || Date.now() - started > SEARCH_MS) window.clearInterval(timer)
    }, 60)
    return () => window.clearInterval(timer)
  }, [step])

  // Follow the target when the window resizes or the page scrolls.
  useEffect(() => {
    const follow = () => {
      if (targetRef.current?.isConnected) setBox(boxOf(targetRef.current))
      else setViewport((value) => value + 1)
    }
    window.addEventListener('resize', follow)
    window.addEventListener('scroll', follow, true)
    return () => {
      window.removeEventListener('resize', follow)
      window.removeEventListener('scroll', follow, true)
    }
  }, [])

  useLayoutEffect(() => {
    const card = cardRef.current
    if (!card) return
    setPosition(placeCard(box, card.offsetWidth, card.offsetHeight))
  }, [box, index, viewport])

  // Return focus to where it was (the help button or account menu) when the tour ends. This must
  // run before the effect below moves focus into the card.
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    return () => previous?.focus?.()
  }, [])

  // Each step moves focus to its title, so screen readers announce it.
  useEffect(() => { titleRef.current?.focus() }, [index])

  // Keyboard: arrows move between steps, Escape ends the tour, Tab stays inside the card.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') { event.preventDefault(); closeRef.current(false); return }
      if (event.key === 'ArrowRight') { event.preventDefault(); next(); return }
      if (event.key === 'ArrowLeft') { event.preventDefault(); back(); return }
      const card = cardRef.current
      if (event.key !== 'Tab' || !card) return
      const focusable = [...card.querySelectorAll<HTMLElement>('button:not([disabled])')]
      const first = focusable[0]
      const final = focusable.at(-1)
      if (event.shiftKey && (document.activeElement === first || document.activeElement === titleRef.current)) { event.preventDefault(); final?.focus() }
      else if (!event.shiftKey && document.activeElement === final) { event.preventDefault(); first?.focus() }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [next, back])


  return (
    <div className="tour">
      {box ? (
        <div className="tour__spotlight" aria-hidden="true" style={{ top: box.top, left: box.left, width: box.width, height: box.height }} />
      ) : (
        <div className="tour__scrim" aria-hidden="true" />
      )}
      <div
        ref={cardRef}
        className="tour__card"
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        aria-describedby="tour-body"
        style={position ?? { visibility: 'hidden' }}
      >
        <div className="tour__head">
          <span className="tour__progress">Step {index + 1} of {steps.length}</span>
          <button type="button" className="icon-button icon-button--sm" onClick={() => onClose(false)} aria-label="End the tour"><X /></button>
        </div>
        <h2 id="tour-title" ref={titleRef} tabIndex={-1}>{step.title}</h2>
        <p id="tour-body" className="tour__body">{step.body}</p>
        {(step.can?.length || step.cannot?.length) ? (
          <div className="tour__lists">
            {step.can?.length ? (
              <div className="tour__list">
                <h3>You can</h3>
                <ul>{step.can.map((item) => <li key={item}><Check aria-hidden="true" className="tour__icon--can" />{item}</li>)}</ul>
              </div>
            ) : null}
            {step.cannot?.length ? (
              <div className="tour__list">
                <h3>You cannot</h3>
                <ul>{step.cannot.map((item) => <li key={item}><X aria-hidden="true" className="tour__icon--cannot" />{item}</li>)}</ul>
              </div>
            ) : null}
          </div>
        ) : null}
        <div className="tour__dots" aria-hidden="true">
          {steps.map((item, position) => <span key={item.id} className={`tour__dot ${position === index ? 'tour__dot--active' : ''}`} />)}
        </div>
        <div className="tour__foot">
          {!last && <button type="button" className="text-button" onClick={() => onClose(false)}>Skip tour</button>}
          <button type="button" className="button button--secondary" onClick={back} disabled={index === 0}><ArrowLeft aria-hidden="true" />Back</button>
          <button type="button" className="button button--primary" onClick={next}>{last ? 'Finish' : 'Next'}{!last && <ArrowRight aria-hidden="true" />}</button>
        </div>
      </div>
    </div>
  )
}

export function TourPrompt({ name, onStart, onDismiss }: { name: string; onStart: () => void; onDismiss: () => void }) {
  return (
    <section className="tour-prompt" aria-label="Product tour">
      <span className="tour-prompt__icon" aria-hidden="true"><Compass /></span>
      <div>
        <h2>New to VeriDeploy, {name.split(' ')[0]}?</h2>
        <p>Take a two-minute tour of what you can do here. You can start it again from the help button at any time.</p>
        <div className="tour-prompt__actions">
          <button type="button" className="button button--primary button--sm" onClick={onStart}>Start the tour</button>
          <button type="button" className="button button--ghost button--sm" onClick={onDismiss}>Not now</button>
        </div>
      </div>
    </section>
  )
}
