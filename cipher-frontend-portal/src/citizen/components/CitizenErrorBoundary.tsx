import React from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';

interface CitizenErrorBoundaryProps {
  onReturnHome?: () => void;
  children: React.ReactNode;
}

interface CitizenErrorBoundaryState {
  hasError: boolean;
}

export class CitizenErrorBoundary extends React.Component<
  CitizenErrorBoundaryProps,
  CitizenErrorBoundaryState
> {
  state: CitizenErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): CitizenErrorBoundaryState {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div
          role="alert"
          className="max-w-xl mx-auto my-16 p-6 rounded-2xl bg-white border border-[#E8E4DC] text-[#17283E] space-y-4"
        >
          <div className="flex items-center gap-2.5 text-[#B94B47] font-heading font-bold text-lg">
            <AlertTriangle className="w-5 h-5 shrink-0" />
            <h1>Citizen Portal encountered an unexpected view error</h1>
          </div>
          <p className="text-sm text-[#697586] leading-relaxed">
            The rest of CIPHER remains unaffected. You can reset this view or return to the landing page.
          </p>
          <div className="flex flex-wrap gap-3">
            <button
              type="button"
              onClick={() => this.setState({ hasError: false })}
              className="inline-flex items-center gap-2 px-4 min-h-[44px] rounded-xl bg-[#17283E] text-white text-sm font-semibold"
            >
              <RotateCcw className="w-4 h-4" />
              <span>Retry View</span>
            </button>
            {this.props.onReturnHome && (
              <button
                type="button"
                onClick={this.props.onReturnHome}
                className="inline-flex items-center px-4 min-h-[44px] rounded-xl border border-[#E8E4DC] bg-[#F8F7F3] text-sm font-semibold text-[#17283E]"
              >
                Return to Landing Page
              </button>
            )}
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
