import React from 'react';
import { LanguageCode } from '../../types/cipher';
import { CaseSectionId } from '../cases/caseTypes';
import { CaseWorkspace } from '../cases/workspace/CaseWorkspace';
import { CitizenErrorBoundary } from '../components/CitizenErrorBoundary';

export interface CaseWorkspacePageProps {
  caseReference: string | null;
  invalidReason?: string | null;
  initialSection?: CaseSectionId | null;
  language: LanguageCode;
  onBackToLibrary: () => void;
  onOpenHelp: () => void;
  onReturnHome: () => void;
}

/**
 * Lazy-loaded route boundary for individual grievance case workspaces.
 * Isolates case runtime failures inside its own `CitizenErrorBoundary`.
 */
export const CaseWorkspacePage: React.FC<CaseWorkspacePageProps> = ({
  caseReference,
  invalidReason,
  initialSection = null,
  language,
  onBackToLibrary,
  onOpenHelp,
  onReturnHome,
}) => {
  return (
    <CitizenErrorBoundary onReturnHome={onReturnHome}>
      <CaseWorkspace
        caseReference={caseReference}
        invalidReason={invalidReason}
        initialSection={initialSection}
        language={language}
        onBackToLibrary={onBackToLibrary}
        onOpenHelp={onOpenHelp}
      />
    </CitizenErrorBoundary>
  );
};

export default CaseWorkspacePage;
