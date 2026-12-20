import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Heart } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { useI18n } from '@/i18n';
import { cn } from '@/lib/utils';
import type { ReactionKind } from '@/lib/types';
import { REACTION_GLYPHS, REACTION_KINDS } from './reactions';

export type ReactionCounts = Partial<Record<ReactionKind, number>>;

export function reactionTotal(counts: ReactionCounts): number {
  return REACTION_KINDS.reduce((total, kind) => total + (counts[kind] ?? 0), 0);
}

const GUTTER = 8;

function scrollingAncestor(element: HTMLElement | null): HTMLElement | null {
  for (let node = element?.parentElement ?? null; node; node = node.parentElement) {
    const overflow = window.getComputedStyle(node).overflowY;
    if (overflow === 'auto' || overflow === 'scroll') return node;
  }
  return null;
}

/**
 * The kinds people actually picked, as small chips.
 *
 * `labelled` is for the row that stands on its own (the post's tally line): it becomes a
 * group named "Reactions" whose chips each say the kind and its count, so a screen
 * reader gets "Love 3, Haha 1" instead of a run of emoji. Inside the trigger the chips
 * stay decorative, because the button's own label carries the tally.
 */
export function ReactionGlyphs({
  counts,
  limit = 3,
  labelled = false,
}: {
  counts: ReactionCounts;
  limit?: number;
  labelled?: boolean;
}) {
  const { t } = useI18n();
  const used = REACTION_KINDS.filter((kind) => (counts[kind] ?? 0) > 0);
  if (used.length === 0) return null;
  const chips = (
    <span className="flex -space-x-1 rtl:space-x-reverse" aria-hidden>
      {used.slice(0, limit).map((kind) => (
        <span key={kind} className="rounded-full bg-surface-2 px-1 text-[11px] leading-5">
          {REACTION_GLYPHS[kind]}
        </span>
      ))}
    </span>
  );
  if (!labelled) return chips;
  return (
    <span role="group" aria-label={t('feed.reaction.summary')} className="inline-flex items-center">
      {chips}
      {/* Every kind is named, not only the three chips that fit, so the count adds up. */}
      <span className="sr-only">
        {used.map((kind) => `${t(`feed.reaction.${kind}`)} ${counts[kind] ?? 0}`).join(', ')}
      </span>
    </span>
  );
}

/**
 * The reaction trigger and its picker.
 *
 * Posts and comments share this so both behave the same: one control that sets a kind
 * and takes it back when the same kind is picked again, Escape and a click elsewhere
 * close the picker, focus moves to the first kind on open and back to the trigger on
 * close, and every option is a 44x44 target.
 *
 * `onPick` may return a promise; the picker stays open until it settles and then closes,
 * so a slow request never leaves the menu looking like it did nothing.
 */
export function ReactionControl({
  reaction,
  counts,
  onPick,
  compact = false,
}: {
  reaction: ReactionKind | null;
  counts: ReactionCounts;
  onPick: (kind: ReactionKind) => void | Promise<unknown>;
  compact?: boolean;
}) {
  const { t } = useI18n();
  const [pickerOpen, setPickerOpen] = useState(false);
  // Where the panel hangs is measured, never guessed: its rendered width decides which
  // edge it aligns to and whether it has to be narrowed, and its rendered height (which
  // changes once the options wrap) decides whether it opens upwards.
  const [placement, setPlacement] = useState<{ anchor: 'left' | 'right' | 'center'; maxWidth: number | null }>({
    anchor: 'left',
    maxWidth: null,
  });
  const [dropUp, setDropUp] = useState(true);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const pickerRef = useRef<HTMLDivElement | null>(null);
  const firstOptionRef = useRef<HTMLButtonElement | null>(null);
  const total = reactionTotal(counts);
  // The trigger's visible content is emoji and a bare number, and an aria-label replaces
  // it, so the label has to carry the count itself or the tally is lost to a screen reader.
  const tally = total === 1 ? t('feed.reactionsOne') : t('feed.reactionsCount', { count: total });
  const triggerLabel = `${reaction ? t(`feed.reaction.${reaction}`) : t('feed.react')}${
    total > 0 ? `, ${tally}` : ''
  }`;

  const closePicker = () => {
    setPickerOpen(false);
    triggerRef.current?.focus();
  };

  const openPicker = () => {
    // Measure the panel's natural width on every opening. Keeping the width the last open
    // was narrowed to would make this open's fit decision from a constrained measurement,
    // and the panel would then render wider than the space it was placed for.
    setPlacement({ anchor: 'left', maxWidth: null });
    setPickerOpen(true);
  };

  const boundsOf = (trigger: HTMLElement): DOMRect => {
    const scroller = scrollingAncestor(trigger);
    if (scroller) return scroller.getBoundingClientRect();
    // No scrolling ancestor: the viewport is what can clip it.
    return new DOMRect(0, 0, window.innerWidth, window.innerHeight);
  };

  // Horizontal fit, in physical terms so it reads the same in both directions: hang from
  // the trigger's left edge when the panel fits to the right of it, from the right edge
  // when it only fits to the left, from the middle when that is the only way to keep one
  // row, and narrow it to the roomier side when it fits none of those. Without this the
  // panel ran off the viewport and the last kinds could not be tapped.
  useLayoutEffect(() => {
    if (!pickerOpen) return;
    const trigger = triggerRef.current;
    const picker = pickerRef.current;
    if (!trigger || !picker) return;
    const bounds = boundsOf(trigger);
    const rect = trigger.getBoundingClientRect();
    const width = picker.getBoundingClientRect().width;
    const roomRight = bounds.right - rect.left;
    const roomLeft = rect.right - bounds.left;
    const middle = (rect.left + rect.right) / 2;
    let anchor: 'left' | 'right' | 'center' = 'left';
    let maxWidth: number | null = null;
    if (width + GUTTER <= roomRight) {
      anchor = 'left';
    } else if (width + GUTTER <= roomLeft) {
      anchor = 'right';
    } else if (middle - width / 2 >= bounds.left + GUTTER && middle + width / 2 <= bounds.right - GUTTER) {
      anchor = 'center';
    } else if (roomRight >= roomLeft) {
      maxWidth = Math.max(140, Math.floor(roomRight - GUTTER));
    } else {
      anchor = 'right';
      maxWidth = Math.max(140, Math.floor(roomLeft - GUTTER));
    }
    setPlacement((current) =>
      current.anchor === anchor && current.maxWidth === maxWidth ? current : { anchor, maxWidth },
    );
  }, [pickerOpen]);

  // Vertical fit, measured after the width above is applied, so a panel that wrapped to
  // two rows is measured at its real height rather than a one-row guess.
  useLayoutEffect(() => {
    if (!pickerOpen) return;
    const trigger = triggerRef.current;
    const picker = pickerRef.current;
    if (!trigger || !picker) return;
    const bounds = boundsOf(trigger);
    const room = trigger.getBoundingClientRect().top - bounds.top;
    setDropUp(room >= picker.getBoundingClientRect().height + GUTTER);
  }, [pickerOpen, placement]);

  useEffect(() => {
    if (!pickerOpen) return;
    firstOptionRef.current?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.stopPropagation();
        setPickerOpen(false);
        triggerRef.current?.focus();
      }
    }
    function onPointerDown(event: MouseEvent | TouchEvent) {
      const target = event.target as Node | null;
      if (!target) return;
      if (pickerRef.current?.contains(target) || triggerRef.current?.contains(target)) return;
      setPickerOpen(false);
      triggerRef.current?.focus();
    }
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('touchstart', onPointerDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('touchstart', onPointerDown);
    };
  }, [pickerOpen]);

  const pick = (kind: ReactionKind) => {
    const result = onPick(kind);
    if (result && typeof (result as Promise<unknown>).then === 'function') {
      void (result as Promise<unknown>).then(closePicker, closePicker);
    } else {
      closePicker();
    }
  };

  return (
    <div className="relative inline-flex">
      <Button
        ref={triggerRef}
        size="sm"
        variant="ghost"
        className={cn(
          'gap-1.5',
          compact && 'h-11 min-w-11 px-1.5 text-[11px]',
          reaction && 'text-[color:var(--primary)]',
        )}
        onClick={() => (pickerOpen ? closePicker() : openPicker())}
        aria-expanded={pickerOpen}
        aria-label={triggerLabel}
      >
        {compact ? (
          total > 0 ? (
            <span className="inline-flex items-center gap-1">
              <ReactionGlyphs counts={counts} />
              {total}
            </span>
          ) : (
            <>
              <Heart className="h-3 w-3" />
              {t('feed.react')}
            </>
          )
        ) : (
          <>
            {reaction ? (
              <span aria-hidden className="text-base leading-none">
                {REACTION_GLYPHS[reaction]}
              </span>
            ) : (
              <Heart className="h-4 w-4" />
            )}
            {total > 0 ? total : t('feed.react')}
          </>
        )}
      </Button>
      {pickerOpen ? (
        <div
          ref={pickerRef}
          role="group"
          aria-label={t('feed.reaction.picker')}
          style={placement.maxWidth ? { maxWidth: placement.maxWidth } : undefined}
          className={cn(
            'absolute z-10 flex w-max flex-wrap items-center gap-1 rounded-xl border bg-surface-2 p-1 shadow-card',
            placement.anchor === 'left'
              ? 'left-0'
              : placement.anchor === 'right'
                ? 'right-0'
                : 'left-1/2 -translate-x-1/2',
            dropUp ? 'bottom-full mb-1' : 'top-full mt-1',
          )}
        >
          {REACTION_KINDS.map((kind, index) => (
            <button
              key={kind}
              ref={index === 0 ? firstOptionRef : undefined}
              type="button"
              onClick={() => pick(kind)}
              aria-label={t(`feed.reaction.${kind}`)}
              aria-pressed={reaction === kind}
              className={cn(
                'flex h-11 w-11 items-center justify-center rounded-lg text-lg leading-none transition-transform hover:scale-105 focus-visible:scale-105',
                reaction === kind && 'bg-surface',
              )}
            >
              <span aria-hidden>{REACTION_GLYPHS[kind]}</span>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
