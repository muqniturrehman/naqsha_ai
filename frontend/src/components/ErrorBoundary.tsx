import { Component, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
}
interface State {
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: { componentStack?: string }) {
    // Logged, never shown to the user as a stack trace.
    console.error('ErrorBoundary caught', error, info.componentStack);
  }

  reset = () => this.setState({ error: null });

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="flex h-full items-center justify-center bg-surface-panel p-8">
        <div className="max-w-md space-y-3 rounded-md border border-fail/40 bg-surface p-4 text-sm">
          <h1 className="text-base font-semibold text-fail">Something went wrong.</h1>
          <p className="text-ink-soft">
            NaqshaAI hit an unexpected error in the editor. Your plan JSON is
            not lost — reload the page and open your most recent project from
            the top bar.
          </p>
          <details className="text-[11px] text-ink-muted">
            <summary className="cursor-pointer select-none">
              Technical details
            </summary>
            <pre className="mt-1 max-h-32 overflow-auto rounded bg-surface-panel p-2">
              {this.state.error.message}
            </pre>
          </details>
          <div className="flex gap-2">
            <button className="btn btn-primary" onClick={() => location.reload()}>
              Reload
            </button>
            <button className="btn" onClick={this.reset}>
              Try again
            </button>
          </div>
        </div>
      </div>
    );
  }
}
