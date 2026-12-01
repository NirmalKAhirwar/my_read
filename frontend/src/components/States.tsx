import type { ReactNode } from "react";

interface ErrorStateProps {
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ message, onRetry }: ErrorStateProps) {
  return (
    <div className="state-card state-error" role="alert">
      <span className="state-icon" aria-hidden="true">
        ⚠
      </span>
      <h2>Something went wrong</h2>
      <p>{message}</p>
      {onRetry ? (
        <button type="button" className="btn btn-secondary" onClick={onRetry}>
          Try again
        </button>
      ) : null}
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  children: ReactNode;
  icon?: string;
}

export function EmptyState({ title, children, icon = "📚" }: EmptyStateProps) {
  return (
    <div className="state-card">
      <span className="state-icon" aria-hidden="true">
        {icon}
      </span>
      <h2>{title}</h2>
      <div className="state-copy">{children}</div>
    </div>
  );
}
