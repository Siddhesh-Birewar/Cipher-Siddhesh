export type GenderOption = 'Male' | 'Female' | 'Transgender';

export interface GeoCountry {
  code: string;
  name: string;
  dial_code: string;
  postal_label: string;
  postal_placeholder: string;
  postal_regex: string;
  requires_state_district: boolean;
}

export interface GeoState {
  code: string;
  name: string;
  type: 'State' | 'UT';
  districts: string[];
}

export interface GeoDataset {
  version: string;
  countries: GeoCountry[];
  india_states: GeoState[];
}

export interface CitizenPortalProfile {
  auth_user_id: string;
  email: string | null;
  full_name: string;
  gender: GenderOption;
  address: string;
  country_code: string;
  state_code: string | null;
  district_code: string | null;
  postal_code: string;
  mobile_number: string;
  secondary_phone: string | null;
  profile_status: 'PENDING_ACTIVATION' | 'ACTIVE' | 'SUSPENDED';
  mobile_verified: boolean;
  created_at: string | null;
  updated_at: string | null;
}

/**
 * Validate internal portal redirect path (`next`) to prevent open-redirect attacks.
 */
export function sanitizeNextPortalPath(rawNext: string | null | undefined): string {
  const val = (rawNext || '').trim();
  if (!val || !val.startsWith('/') || val.startsWith('//') || val.includes('://')) {
    return '/intake';
  }
  if (val.startsWith('/auth/')) {
    return '/intake';
  }
  return val;
}
