import { describe, expect, it } from 'vitest';
import { act, render, screen } from '@testing-library/react';
import { ToastProvider, useToast } from '@/components/ui/Toast';

function Trigger() {
  const toast = useToast();
  return (
    <div>
      <button type="button" onClick={() => toast.push('Settings saved', 'success')}>
        save once
      </button>
      <button
        type="button"
        onClick={() => {
          toast.push('Settings saved', 'success');
          toast.push('Settings saved', 'success');
        }}
      >
        save twice
      </button>
      <button
        type="button"
        onClick={() => {
          toast.push('One');
          toast.push('Two');
          toast.push('Three');
          toast.push('Four');
        }}
      >
        four different
      </button>
    </div>
  );
}

function wrap() {
  return render(
    <ToastProvider>
      <Trigger />
    </ToastProvider>,
  );
}

describe('toasts', () => {
  it('shows a repeated message once instead of stacking it', () => {
    wrap();
    act(() => screen.getByRole('button', { name: /save twice/i }).click());
    expect(screen.getAllByText('Settings saved')).toHaveLength(1);
  });

  it('keeps at most three different toasts', () => {
    wrap();
    act(() => screen.getByRole('button', { name: /four different/i }).click());
    expect(screen.queryByText('One')).not.toBeInTheDocument();
    expect(screen.getByText('Two')).toBeInTheDocument();
    expect(screen.getByText('Four')).toBeInTheDocument();
  });
});
