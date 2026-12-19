import { useEffect, useRef } from 'react';
import { useI18n } from '@/i18n';

/**
 * A small emoji palette for the composer.
 *
 * No dependency and no remote list: a fixed, readable set that covers what people actually
 * send in a message. Choosing one inserts it at the caret rather than replacing the draft,
 * and Escape or an outside click puts the panel away.
 */
const EMOJI = [
  '😀', '😄', '😁', '😆', '😅', '😂', '🙂', '😉', '😊', '😍',
  '😘', '😗', '😙', '😚', '😋', '😜', '🤪', '😝', '🤗', '🤔',
  '🤨', '😐', '😑', '😶', '🙄', '😏', '😴', '😌', '😔', '😪',
  '😷', '🤒', '🤕', '🤢', '🤮', '🥵', '🥶', '😵', '🤯', '🤠',
  '🥳', '😎', '🤓', '🧐', '😕', '😟', '🙁', '😮', '😯', '😲',
  '😳', '🥺', '😢', '😭', '😱', '😖', '😣', '😞', '😓', '😩',
  '👍', '👎', '👌', '✌️', '🤞', '🤝', '👏', '🙌', '🙏', '💪',
  '❤️', '🧡', '💛', '💚', '💙', '💜', '🖤', '🤍', '💔', '💯',
  '🔥', '✨', '🎉', '🎊', '🌹', '☀️', '🌙', '⭐', '✅', '❌',
];

export function EmojiPicker({
  onSelect,
  onClose,
  ignoreRef,
}: {
  onSelect: (emoji: string) => void;
  onClose: () => void;
  ignoreRef?: React.RefObject<HTMLElement | null>;
}) {
  const { t } = useI18n();
  const panelRef = useRef<HTMLDivElement | null>(null);
  const firstRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    firstRef.current?.focus();
  }, []);

  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.stopPropagation();
        onClose();
      }
    }
    function onPointerDown(event: MouseEvent | TouchEvent) {
      const target = event.target as Node | null;
      if (!target) return;
      if (panelRef.current?.contains(target) || ignoreRef?.current?.contains(target)) return;
      onClose();
    }
    document.addEventListener('keydown', onKeyDown);
    document.addEventListener('mousedown', onPointerDown);
    document.addEventListener('touchstart', onPointerDown);
    return () => {
      document.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('mousedown', onPointerDown);
      document.removeEventListener('touchstart', onPointerDown);
    };
  }, [onClose, ignoreRef]);

  return (
    <div
      ref={panelRef}
      role="dialog"
      aria-label={t('messages.emoji')}
      className="absolute bottom-full end-0 z-30 mb-2 w-64 rounded-xl border bg-surface p-2 shadow-xl"
    >
      <div className="grid max-h-56 grid-cols-8 gap-1 overflow-y-auto">
        {EMOJI.map((emoji, index) => (
          <button
            key={emoji}
            ref={index === 0 ? firstRef : undefined}
            type="button"
            onClick={() => onSelect(emoji)}
            className="grid h-8 w-8 place-items-center rounded-lg text-lg hover:bg-surface-2"
            aria-label={emoji}
          >
            {emoji}
          </button>
        ))}
      </div>
    </div>
  );
}
