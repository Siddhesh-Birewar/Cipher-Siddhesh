import React from 'react';
import { ArrowLeft } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { Button } from '../components/ui/Button';
import { Surface } from '../components/ui/Surface';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { CitizenStaticRouteId } from '../routes';

interface NotFoundPageProps {
  subPath: string;
  language: LanguageCode;
  onNavigate: (route: CitizenStaticRouteId) => void;
}

export const NotFoundPage: React.FC<NotFoundPageProps> = ({
  subPath,
  language,
  onNavigate,
}) => {
  const copy = CITIZEN_COPY[language].pages;

  return (
    <Surface
      level={1}
      padding="lg"
      className="w-full max-w-[680px] mx-auto text-center space-y-4 my-8"
      aria-labelledby="citizen-not-found-heading"
    >
      <h1 id="citizen-not-found-heading" className="citizen-section-title devanagari-safe">
        {copy.notFoundTitle}
      </h1>
      <p className="text-sm text-[var(--citizen-text-secondary)]">
        No Citizen Portal route matches{' '}
        <code className="font-mono px-1.5 py-0.5 rounded bg-[var(--citizen-surface-muted)]">
          {subPath || '/'}
        </code>
        .
      </p>
      <div className="pt-2 flex justify-center">
        <Button variant="primary" size="md" onClick={() => onNavigate('conversation')}>
          <ArrowLeft className="w-4 h-4" aria-hidden="true" />
          <span className="devanagari-safe">{copy.returnHome}</span>
        </Button>
      </div>
    </Surface>
  );
};
