import React, { useEffect, useMemo, useState } from 'react';
import { CheckCircle2, Download, LogOut, Mail, ShieldCheck, Trash2, User } from 'lucide-react';
import { LANGUAGES } from '../../data/translations';
import { LanguageCode } from '../../types/cipher';
import { useCitizenAuth } from '../auth/AuthContext';
import { GeoDataset, GenderOption } from '../auth/authTypes';
import rawGeoData from '../auth/geoData.json';
import { supabase } from '../auth/supabaseClient';
import { CitizenErrorBoundary } from '../components/CitizenErrorBoundary';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { EditorialArrival } from '../components/motion/EditorialArrival';
import { OperationalStatePanel } from '../components/OperationalStatePanel';
import { Button } from '../components/ui/Button';
import { Surface } from '../components/ui/Surface';
import { CITIZEN_COPY } from '../i18n/citizenCopy';
import { useCitizenDraft } from '../state/CitizenDraftContext';
import {
  buildLegacyCitizenDraftExportText,
  clearLegacyCitizenStorage,
  inspectLegacyCitizenStorage,
  LegacyCitizenStorageInspection,
} from '../utils/legacyStorage';

const GEO_DATA = rawGeoData as GeoDataset;

interface ProfilePageProps {
  language: LanguageCode;
  onChangeLanguage: (lang: LanguageCode) => void;
}

export const ProfilePage: React.FC<ProfilePageProps> = ({
  language,
  onChangeLanguage,
}) => {
  const auth = useCitizenAuth();
  const { serverSession, isDraftDirty, hasUnsentComposerText } = useCitizenDraft();
  const copy = CITIZEN_COPY[language].pages;
  const prefCopy = CITIZEN_COPY[language].preferences;
  const hasUnsavedWork = (!serverSession && isDraftDirty) || hasUnsentComposerText;

  const [fullName, setFullName] = useState('');
  const [gender, setGender] = useState<GenderOption>('Male');
  const [address, setAddress] = useState('');
  const [countryCode, setCountryCode] = useState('IN');
  const [stateCode, setStateCode] = useState('');
  const [districtCode, setDistrictCode] = useState('');
  const [postalCode, setPostalCode] = useState('');
  const [mobileNumber, setMobileNumber] = useState('');
  const [secondaryPhone, setSecondaryPhone] = useState('');

  const [saving, setSaving] = useState(false);
  const [saveMsg, setSaveMsg] = useState('');
  const [saveErr, setSaveErr] = useState('');

  const [newEmail, setNewEmail] = useState('');
  const [emailMsg, setEmailMsg] = useState('');
  const [emailErr, setEmailErr] = useState('');

  const [legacyInspection, setLegacyInspection] = useState<LegacyCitizenStorageInspection>(() =>
    inspectLegacyCitizenStorage()
  );
  const [legacyClearedMsg, setLegacyClearedMsg] = useState('');
  const [signOutDialogOpen, setSignOutDialogOpen] = useState(false);
  const [clearLegacyDialogOpen, setClearLegacyDialogOpen] = useState(false);

  useEffect(() => {
    if (!auth.profile) return;
    setFullName(auth.profile.full_name || '');
    setGender(auth.profile.gender || 'Male');
    setAddress(auth.profile.address || '');
    setCountryCode(auth.profile.country_code || 'IN');
    setStateCode(auth.profile.state_code || '');
    setDistrictCode(auth.profile.district_code || '');
    setPostalCode(auth.profile.postal_code || '');
    setMobileNumber(auth.profile.mobile_number || '');
    setSecondaryPhone(auth.profile.secondary_phone || '');
  }, [auth.profile]);

  const selectedCountry = useMemo(
    () => GEO_DATA.countries.find((c) => c.code === countryCode) || GEO_DATA.countries[0],
    [countryCode]
  );
  const selectedState = useMemo(
    () => GEO_DATA.india_states.find((s) => s.code === stateCode) || null,
    [stateCode]
  );

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveMsg('');
    setSaveErr('');
    if (!auth.session?.access_token) return;
    setSaving(true);
    try {
      const resp = await fetch('/api/v1/citizen/auth/profile', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${auth.session.access_token}`,
        },
        body: JSON.stringify({
          full_name: fullName.trim(),
          gender,
          address: address.trim(),
          country_code: countryCode,
          state_code: selectedCountry.requires_state_district ? stateCode : null,
          district_code: selectedCountry.requires_state_district ? districtCode : null,
          postal_code: postalCode.trim(),
          mobile_number: mobileNumber.trim(),
          secondary_phone: secondaryPhone.trim() || null,
        }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        setSaveErr(data?.detail?.message || data?.detail || 'Unable to update profile.');
        return;
      }
      if (data?.profile) {
        auth.setProfile(data.profile);
      }
      setSaveMsg('Profile details updated securely.');
    } catch {
      setSaveErr('Unable to reach the profile service.');
    } finally {
      setSaving(false);
    }
  };

  const handleEmailChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setEmailMsg('');
    setEmailErr('');
    const clean = newEmail.trim().toLowerCase();
    if (!clean) return;
    const { error } = await supabase.auth.updateUser({ email: clean });
    if (error) {
      setEmailErr(error.message || 'Unable to initiate email change.');
      return;
    }
    setEmailMsg('Confirmation links have been sent to verify your new email address.');
    setNewEmail('');
  };

  const handleRequestSignOut = () => {
    if (!hasUnsavedWork) {
      void auth.signOut();
      return;
    }
    setSignOutDialogOpen(true);
  };

  const handleExportLegacyDraft = () => {
    const content = buildLegacyCitizenDraftExportText();
    if (!content) return;
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'CIPHER-Legacy-Unregistered-Draft.txt';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleClearLegacyStorage = () => {
    const cleared = clearLegacyCitizenStorage();
    setLegacyInspection(inspectLegacyCitizenStorage());
    if (cleared) {
      setLegacyClearedMsg(prefCopy.legacyClearedNote);
    }
  };

  return (
    <section aria-labelledby="profile-heading" className="max-w-[840px] space-y-8 pb-10">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <EditorialArrival
          titleId="profile-heading"
          title={copy.accountTitle}
          subtitle={copy.accountSubtitle}
        />
        <Button type="button" variant="secondary" onClick={handleRequestSignOut}>
          <LogOut className="w-4 h-4 mr-1.5" aria-hidden="true" />
          Sign Out
        </Button>
      </div>

      {auth.profileLoading && !auth.profile && (
        <OperationalStatePanel
          kind="loading"
          title={prefCopy.sessionCheckingTitle}
          description={prefCopy.sessionCheckingBody}
        />
      )}

      {auth.profile && (
        <Surface className="p-6 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#EAE6DE] pb-4">
            <div className="flex items-center gap-2.5">
              <User className="w-5 h-5 text-[#7D5D2E]" aria-hidden="true" />
              <div>
                <h2 className="text-base font-semibold text-[#17283E]">
                  Registered Citizen Profile
                </h2>
                <p className="text-xs text-[#536170]">
                  Account Email: <span className="font-mono text-[#17283E]">{auth.user?.email || auth.profile.email}</span>
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="inline-flex items-center gap-1 rounded-full bg-[#EDF6F4] border border-[#287B69]/30 px-2.5 py-1 text-[#1E6354] font-medium">
                <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                Email Activated ({auth.profile.profile_status})
              </span>
              <span className="inline-flex items-center rounded-full bg-[#F4EFE6] border border-[#D8BD91] px-2.5 py-1 text-[#7D5D2E]">
                Mobile: Contact only (not SMS verified)
              </span>
            </div>
          </div>

          {saveMsg && (
            <div className="rounded-xl border border-[#287B69]/30 bg-[#EDF6F4] px-4 py-2.5 text-xs text-[#1E6354] flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{saveMsg}</span>
            </div>
          )}
          {saveErr && (
            <div role="alert" className="rounded-xl border border-[#B94B47]/40 bg-[#FCF3F2] px-4 py-2.5 text-xs text-[#9E3633]">
              {saveErr}
            </div>
          )}

          <form onSubmit={handleSaveProfile} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="prof-name" className="block text-xs font-medium text-[#536170] mb-1">
                  Full Name
                </label>
                <input
                  id="prof-name"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                />
              </div>

              <div>
                <label htmlFor="prof-gender" className="block text-xs font-medium text-[#536170] mb-1">
                  Gender
                </label>
                <select
                  id="prof-gender"
                  value={gender}
                  onChange={(e) => setGender(e.target.value as GenderOption)}
                  className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                >
                  <option value="Male">Male</option>
                  <option value="Female">Female</option>
                  <option value="Transgender">Transgender</option>
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="prof-address" className="block text-xs font-medium text-[#536170] mb-1">
                Residential Address
              </label>
              <textarea
                id="prof-address"
                rows={2}
                required
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="prof-country" className="block text-xs font-medium text-[#536170] mb-1">
                  Country
                </label>
                <select
                  id="prof-country"
                  value={countryCode}
                  onChange={(e) => {
                    setCountryCode(e.target.value);
                    setStateCode('');
                    setDistrictCode('');
                    setPostalCode('');
                  }}
                  className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                >
                  {GEO_DATA.countries.map((c) => (
                    <option key={c.code} value={c.code}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="prof-postal" className="block text-xs font-medium text-[#536170] mb-1">
                  {selectedCountry.postal_label}
                </label>
                <input
                  id="prof-postal"
                  type="text"
                  required
                  value={postalCode}
                  onChange={(e) => setPostalCode(e.target.value)}
                  className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                />
              </div>
            </div>

            {selectedCountry.requires_state_district && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label htmlFor="prof-state" className="block text-xs font-medium text-[#536170] mb-1">
                    State / Union Territory
                  </label>
                  <select
                    id="prof-state"
                    value={stateCode}
                    onChange={(e) => {
                      setStateCode(e.target.value);
                      setDistrictCode('');
                    }}
                    className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                  >
                    <option value="">Select State / UT</option>
                    {GEO_DATA.india_states.map((s) => (
                      <option key={s.code} value={s.code}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="prof-district" className="block text-xs font-medium text-[#536170] mb-1">
                    District
                  </label>
                  <select
                    id="prof-district"
                    value={districtCode}
                    disabled={!stateCode}
                    onChange={(e) => setDistrictCode(e.target.value)}
                    className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                  >
                    <option value="">Select District</option>
                    {(selectedState?.districts || []).map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label htmlFor="prof-mobile" className="block text-xs font-medium text-[#536170] mb-1">
                  Mobile Number (Contact Only)
                </label>
                <input
                  id="prof-mobile"
                  type="tel"
                  required
                  value={mobileNumber}
                  onChange={(e) => setMobileNumber(e.target.value)}
                  className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                />
              </div>

              <div>
                <label htmlFor="prof-sec" className="block text-xs font-medium text-[#536170] mb-1">
                  Secondary / Landline Phone (Optional)
                </label>
                <input
                  id="prof-sec"
                  type="tel"
                  value={secondaryPhone}
                  onChange={(e) => setSecondaryPhone(e.target.value)}
                  className="w-full rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3 py-2 text-sm text-[#17283E]"
                />
              </div>
            </div>

            <div className="pt-2">
              <Button type="submit" disabled={saving}>
                {saving ? 'Saving changes...' : 'Save Profile Details'}
              </Button>
            </div>
          </form>
        </Surface>
      )}

      {/* Email Change (via Supabase Confirmation) */}
      <Surface className="p-6 space-y-3">
        <div className="flex items-center gap-2">
          <Mail className="w-4 h-4 text-[#7D5D2E]" aria-hidden="true" />
          <h2 className="text-base font-semibold text-[#17283E]">Change Account Email</h2>
        </div>
        <p className="text-xs text-[#536170]">
          Email changes require verification via confirmation links sent to your email.
        </p>
        {emailMsg && <p className="text-xs text-[#1E6354]">{emailMsg}</p>}
        {emailErr && <p className="text-xs text-[#9E3633]">{emailErr}</p>}
        <form onSubmit={handleEmailChange} className="flex flex-col sm:flex-row gap-2">
          <input
            type="email"
            required
            value={newEmail}
            onChange={(e) => setNewEmail(e.target.value)}
            placeholder="new-email@example.com"
            className="flex-1 rounded-xl border border-[#D4CEC3] bg-[#FFFFFF] px-3.5 py-2 text-sm text-[#17283E]"
          />
          <Button type="submit" variant="secondary">
            Request Email Change
          </Button>
        </form>
      </Surface>

      {/* Display Language Preference (UI Only) */}
      <CitizenErrorBoundary>
        <Surface className="p-6 space-y-4">
          <div>
            <h2 className="text-base font-semibold text-[#17283E]">
              {prefCopy.displayLanguageHeading}
            </h2>
            <p className="text-xs text-[#536170] mt-1">{prefCopy.displayLanguageNote}</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {LANGUAGES.map((l) => {
              const active = l.code === language;
              return (
                <button
                  key={l.code}
                  type="button"
                  onClick={() => onChangeLanguage(l.code)}
                  className={`px-3.5 py-2 rounded-xl border text-xs font-medium transition-colors ${
                    active
                      ? 'border-[#17283E] bg-[#17283E] text-[#FFFFFF]'
                      : 'border-[#D4CEC3] bg-[#FFFFFF] text-[#17283E] hover:bg-[#F4EFE6]'
                  }`}
                >
                  {l.nativeLabel}
                </button>
              );
            })}
          </div>
        </Surface>
      </CitizenErrorBoundary>

      {legacyInspection.present && (
        <Surface className="p-5 space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="space-y-1">
              <p className="text-sm font-medium text-[#17283E]">{prefCopy.legacyStorageHeading}</p>
              <p className="text-xs text-[#536170]">{prefCopy.legacyStorageDesc}</p>
              <p className="text-xs text-[#536170]">
                {legacyInspection.classification === 'unsent_draft_only' &&
                  'Detected: unregistered unsent draft text only (never uploaded or verified).'}
                {legacyInspection.classification === 'synthetic_or_unverified_records' &&
                  `Detected: ${legacyInspection.legacyRecordCount} unverified legacy local record(s). These are not official CIPHER grievance records.`}
                {legacyInspection.classification === 'mixed_draft_and_records' &&
                  `Detected: unregistered unsent draft text and ${legacyInspection.legacyRecordCount} unverified legacy local record(s) (not official CIPHER records).`}
                {legacyInspection.classification === 'unreadable' &&
                  'Detected: unreadable legacy prototype browser entry (ignored by the current portal).'}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {legacyInspection.hasUnsentDraft && (
                <Button type="button" variant="secondary" onClick={handleExportLegacyDraft}>
                  <Download className="w-4 h-4 mr-1.5" aria-hidden="true" />
                  Export Unregistered Draft
                </Button>
              )}
              <Button
                type="button"
                variant="secondary"
                onClick={() => setClearLegacyDialogOpen(true)}
              >
                <Trash2 className="w-4 h-4 mr-1.5" aria-hidden="true" />
                {prefCopy.clearLegacyBtn}
              </Button>
            </div>
          </div>
        </Surface>
      )}

      {!legacyInspection.present && legacyClearedMsg && (
        <Surface className="p-4">
          <p className="text-xs text-[#1E6354]">{legacyClearedMsg}</p>
        </Surface>
      )}

      <ConfirmDialog
        open={signOutDialogOpen}
        title="Sign out and discard unsaved draft?"
        description="Your active draft is held only in this tab’s memory and will not survive signing out, refreshing, or closing the page. Sign out anyway?"
        confirmLabel="Discard & sign out"
        cancelLabel="Stay signed in"
        tone="danger"
        onCancel={() => setSignOutDialogOpen(false)}
        onConfirm={() => {
          setSignOutDialogOpen(false);
          void auth.signOut();
        }}
      />

      <ConfirmDialog
        open={clearLegacyDialogOpen}
        title="Remove legacy browser storage entry?"
        description="This will remove only the legacy prototype key (cipher_portal_state_v1) from this browser. Your language preference, sign-in session, and other application settings will not be affected. If you have an unsent draft you want to keep, export it first."
        confirmLabel="Remove legacy data"
        cancelLabel="Keep for now"
        tone="danger"
        onCancel={() => setClearLegacyDialogOpen(false)}
        onConfirm={() => {
          setClearLegacyDialogOpen(false);
          handleClearLegacyStorage();
        }}
      />
    </section>
  );
};
export default ProfilePage;
