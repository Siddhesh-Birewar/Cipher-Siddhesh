export type LanguageCode = 'en' | 'hi' | 'mr';

export type TopNavSection =
  | 'home'
  | 'report'
  | 'grievances'
  | 'notifications'
  | 'help'
  | 'profile';

export type ReportStep =
  | 'channel-selection' // Screen 01
  | 'ai-chat'           // Screen 02 & Screen 03
  | 'voice-report'      // Screen 04
  | 'evidence-upload'   // Screen 05
  | 'review-report'     // Screen 06
  | 'submission-success'; // Screen 07

export type ChannelId =
  | 'ai-chat'
  | 'voice-report'
  | 'evidence-first'
  | 'phone-assistance'
  | 'whatsapp'
  | 'email';

export type FieldOrigin = 'proposed' | 'confirmed' | 'pending';

export interface DraftField {
  value: string;
  origin: FieldOrigin;
  updatedAt?: string;
}

export interface IncidentDraft {
  draftId: string;
  lastSaved: string;
  selectedChannel: ChannelId;
  category: DraftField;
  location: DraftField;
  date: DraftField;
  time: DraftField;
  description: DraftField;
  additionalInfo: DraftField;
  contactPreference: {
    sms: boolean;
    whatsapp: boolean;
    email: boolean;
    phone: string;
    emailAddress: string;
    preferredLanguage: LanguageCode;
  };
}

export interface ChatMessage {
  id: string;
  sender: 'assistant' | 'citizen';
  text: string;
  timestamp: string;
  language?: LanguageCode;
  extractedNote?: string;
  attachmentName?: string;
}

export type EvidenceCategory = 'photo' | 'video' | 'audio' | 'pdf' | 'document';

export interface EvidenceItem {
  id: string;
  name: string;
  category: EvidenceCategory;
  mimeLabel: string;
  sizeLabel: string;
  progress: number;
  status: 'uploading' | 'complete' | 'error';
  errorMessage?: string;
  citizenDescription: string;
  aiSuggestedSummary?: string;
  uploadedAt: string;
  previewUrl?: string;
  fileSha256?: string;
}

export interface PortalNotification {
  id: string;
  title: string;
  body: string;
  timestamp: string;
  read: boolean;
  kind: 'official' | 'draft' | 'system';
  referenceId?: string;
}

export interface CaseCommunicationItem {
  id: string;
  sender: 'department' | 'citizen' | 'system';
  author: string;
  message: string;
  timestamp: string;
}

export interface SubmittedReport {
  referenceId: string;
  submittedDate: string;
  submittedTime: string;
  status: string;
  department: string;
  draftSnapshot: IncidentDraft;
  evidenceCount: number;
  evidenceSnapshot?: EvidenceItem[];
  communications?: CaseCommunicationItem[];
}
