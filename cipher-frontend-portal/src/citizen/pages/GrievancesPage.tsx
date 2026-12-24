import React from 'react';
import { LanguageCode } from '../../types/cipher';
import { GrievanceLibrary } from '../cases/library/GrievanceLibrary';
import { CitizenStaticRouteId } from '../routes';

interface GrievancesPageProps {
  language: LanguageCode;
  onNavigate: (route: CitizenStaticRouteId) => void;
  onOpenCase: (referenceId: string) => void;
}

export const GrievancesPage: React.FC<GrievancesPageProps> = ({
  language,
  onNavigate,
  onOpenCase,
}) => {
  return (
    <GrievanceLibrary
      language={language}
      onNavigate={onNavigate}
      onOpenCase={onOpenCase}
    />
  );
};

export default GrievancesPage;
