import React from 'react';
import { LanguageCode } from '../../types/cipher';
import { CaseSectionId } from '../cases/caseTypes';
import { CitizenErrorBoundary } from '../components/CitizenErrorBoundary';
import { NotificationStream } from '../notifications/components/NotificationStream';
import { SafeNotificationDestination } from '../notifications/notificationNavigation';
import { CitizenStaticRouteId } from '../routes';

interface NotificationsPageProps {
  language: LanguageCode;
  onNavigate: (route: CitizenStaticRouteId) => void;
  onOpenCaseSection: (caseReference: string, section: CaseSectionId) => void;
}

export const NotificationsPage: React.FC<NotificationsPageProps> = ({
  language,
  onNavigate,
  onOpenCaseSection,
}) => {
  const handleNavigateDestination = (dest: SafeNotificationDestination) => {
    if (dest.kind === 'case') {
      onOpenCaseSection(dest.caseReference, dest.section);
    } else if (dest.kind === 'preferences') {
      onNavigate('profile');
    } else if (dest.kind === 'help') {
      onNavigate('help');
    }
  };

  return (
    <CitizenErrorBoundary onReturnHome={() => onNavigate('conversation')}>
      <NotificationStream
        language={language}
        onOpenPreferences={() => onNavigate('profile')}
        onNavigateDestination={handleNavigateDestination}
      />
    </CitizenErrorBoundary>
  );
};

export default NotificationsPage;
