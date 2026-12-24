import React, { useEffect, useMemo, useRef, useState } from 'react';
import 'altcha';
import { AlertCircle, CheckCircle2, Info, Loader2, Lock, Mail, MapPin, ShieldCheck, User } from 'lucide-react';
import { LanguageCode } from '../../types/cipher';
import { Button } from '../components/ui/Button';
import { Surface } from '../components/ui/Surface';
import { AUTH_COPY } from './authCopy';
import { useCitizenAuth } from './AuthContext';
import { localCitizenRegister } from './localAuthClient';
import { GeoDataset, GenderOption } from './authTypes';
import rawGeoData from './geoData.json';

const GEO_DATA = rawGeoData as GeoDataset;

interface RegisterPageProps {
  language: LanguageCode;
  onNavigateLogin: () => void;
  onRegistrationPending: (email: string, message: string) => void;
}

type AltchaState = 'idle' | 'verifying' | 'verified' | 'error';

export const RegisterPage: React.FC<RegisterPageProps> = ({
  language,
  onNavigateLogin,
  onRegistrationPending,
}) => {
  const copy = AUTH_COPY[language];
  const { localAuthEnabled, applyLocalSession } = useCitizenAuth();
  const widgetRef = useRef<HTMLElement | null>(null);
  const [localPassword, setLocalPassword] = useState('');
  const [localConfirmPassword, setLocalConfirmPassword] = useState('');

  // Section A — Personal Details
  const [fullName, setFullName] = useState('');
  const [gender, setGender] = useState<GenderOption | ''>('');

  // Section B — Location & Address (defaults to India)
  const [address, setAddress] = useState('');
  const [countryCode, setCountryCode] = useState('IN');
  const [stateCode, setStateCode] = useState('');
  const [districtCode, setDistrictCode] = useState('');
  const [postalCode, setPostalCode] = useState('');

  // Section C — Contact & Email Activation
  const [mobileDial, setMobileDial] = useState('+91');
  const [mobileNumber, setMobileNumber] = useState('');
  const [secondaryPhone, setSecondaryPhone] = useState('');
  const [email, setEmail] = useState('');

  // Section D — ALTCHA & Submission State
  const [altchaState, setAltchaState] = useState<AltchaState>('idle');
  const [altchaPayload, setAltchaPayload] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const selectedCountry = useMemo(
    () => GEO_DATA.countries.find((c) => c.code === countryCode) || GEO_DATA.countries[0],
    [countryCode]
  );

  const selectedState = useMemo(
    () => GEO_DATA.india_states.find((s) => s.code === stateCode) || null,
    [stateCode]
  );

  const availableDistricts = useMemo(
    () => (selectedState ? selectedState.districts : []),
    [selectedState]
  );

  useEffect(() => {
    const el = widgetRef.current;
    if (!el) return;
    const handleStateChange = (ev: Event) => {
      const detail = (ev as CustomEvent).detail || {};
      const st = String(detail.state || '');
      if (st === 'verifying') {
        setAltchaState('verifying');
      } else if (st === 'verified') {
        setAltchaState('verified');
        setAltchaPayload(String(detail.payload || ''));
        setFieldErrors((prev) => {
          const next = { ...prev };
          delete next.altcha_payload;
          return next;
        });
      } else if (st === 'error') {
        setAltchaState('error');
        setAltchaPayload('');
      } else if (st) {
        setAltchaState('idle');
        setAltchaPayload('');
      }
    };
    const handleVerified = (ev: Event) => {
      const detail = (ev as CustomEvent).detail || {};
      const p = String(detail.payload || '');
      if (p) {
        setAltchaState('verified');
        setAltchaPayload(p);
        setFieldErrors((prev) => {
          const next = { ...prev };
          delete next.altcha_payload;
          return next;
        });
      }
    };
    el.addEventListener('statechange', handleStateChange);
    el.addEventListener('verified', handleVerified);
    return () => {
      el.removeEventListener('statechange', handleStateChange);
      el.removeEventListener('verified', handleVerified);
    };
  }, []);

  const handleCountryChange = (nextCode: string) => {
    setCountryCode(nextCode);
    const nextCountry = GEO_DATA.countries.find((c) => c.code === nextCode);
    setStateCode('');
    setDistrictCode('');
    setPostalCode('');
    if (nextCountry) {
      setMobileDial(nextCountry.dial_code === '+' ? '+' : nextCountry.dial_code);
    }
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.country_code;
      delete next.state_code;
      delete next.district_code;
      delete next.postal_code;
      return next;
    });
  };

  const handleStateChange = (nextStateCode: string) => {
    setStateCode(nextStateCode);
    // Reset district whenever state changes
    setDistrictCode('');
    setFieldErrors((prev) => {
      const next = { ...prev };
      delete next.state_code;
      delete next.district_code;
      return next;
    });
  };

  const resetAltchaWidget = () => {
    setAltchaPayload('');
    setAltchaState('idle');
    const el = widgetRef.current as (HTMLElement & { reset?: () => void }) | null;
    if (el && typeof el.reset === 'function') {
      el.reset();
    }
  };

  const runClientValidation = (): boolean => {
    const errs: Record<string, string> = {};
    if (fullName.trim().length < 2) {
      errs.full_name = 'Please enter your full name (at least 2 characters).';
    }
    if (!gender) {
      errs.gender = 'Please select Male, Female, or Transgender.';
    }
    if (address.trim().length < 5) {
      errs.address = 'Please enter your full residential address.';
    }
    if (selectedCountry.requires_state_district) {
      if (!stateCode) errs.state_code = 'Please select your State or Union Territory.';
      if (!districtCode) errs.district_code = 'Please select your District.';
      if (!/^[1-9][0-9]{5}$/.test(postalCode.trim())) {
        errs.postal_code = 'Enter a valid 6-digit Indian PIN code.';
      }
    } else {
      const re = new RegExp(selectedCountry.postal_regex);
      if (!re.test(postalCode.trim())) {
        errs.postal_code = `Enter a valid ${selectedCountry.postal_label} for ${selectedCountry.name}.`;
      }
    }

    const cleanMob = mobileNumber.replace(/[\s().-]+/g, '');
    if (countryCode === 'IN') {
      if (!/^(?:\+?91)?[6-9]\d{9}$/.test(cleanMob)) {
        errs.mobile_number = 'Enter a valid 10-digit Indian mobile number starting with 6–9.';
      }
    } else if (!/^\+?[0-9]{7,15}$/.test(cleanMob)) {
      errs.mobile_number = 'Enter a valid international phone number (7–15 digits).';
    }

    if (secondaryPhone.trim()) {
      const cleanSec = secondaryPhone.replace(/[\s().-]+/g, '');
      if (!/^\+?[0-9]{6,15}$/.test(cleanSec)) {
        errs.secondary_phone = 'Enter a valid secondary phone number (6–15 digits).';
      }
    }

    if (!/^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/.test(email.trim())) {
      errs.email = 'Please enter a valid email address.';
    }

    if (!altchaPayload) {
      errs.altcha_payload = 'Please complete the ALTCHA verification before submitting.';
    }

    setFieldErrors(errs);
    return Object.keys(errs).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    if (!runClientValidation()) return;

    setSubmitting(true);
    try {
      const formattedMobile =
        countryCode === 'IN'
          ? mobileNumber.trim()
          : mobileNumber.trim().startsWith('+')
            ? mobileNumber.trim()
            : `${mobileDial}${mobileNumber.trim()}`;

      const resp = await fetch('/api/v1/citizen/auth/register', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: fullName.trim(),
          gender,
          address: address.trim(),
          country_code: countryCode,
          state_code: selectedCountry.requires_state_district ? stateCode : null,
          district_code: selectedCountry.requires_state_district ? districtCode : null,
          postal_code: postalCode.trim(),
          mobile_number: formattedMobile,
          secondary_phone: secondaryPhone.trim() || null,
          email: email.trim().toLowerCase(),
          altcha_payload: altchaPayload,
        }),
      });

      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        const detail = data?.detail;
        if (detail && typeof detail === 'object') {
          if (detail.field_errors) setFieldErrors(detail.field_errors);
          setFormError(detail.message || 'Please review the highlighted fields.');
          if (detail.field_errors?.altcha_payload || resp.status === 400) {
            resetAltchaWidget();
          }
        } else {
          setFormError(typeof detail === 'string' ? detail : 'Registration could not be completed. Please try again.');
          resetAltchaWidget();
        }
        return;
      }

      onRegistrationPending(
        email.trim().toLowerCase(),
        data?.message || copy.pendingBody
      );
    } catch {
      setFormError('Unable to reach the registration service. Please check your connection and try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const inputCls = (err?: string) =>
    `w-full rounded-xl border px-3.5 py-2.5 text-sm text-[#17283E] bg-[#FFFFFF] placeholder:text-[#8A94A3] focus:outline-none focus:ring-2 transition-colors ${
      err
        ? 'border-[#B94B47] focus:ring-[#B94B47]/30'
        : 'border-[#D4CEC3] focus:border-[#17283E] focus:ring-[#17283E]/20'
    }`;

  const handleLocalSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    const cleanName = fullName.trim();
    const cleanEmail = email.trim().toLowerCase();
    if (cleanName.length < 2) {
      setFormError('Please enter your full name (at least 2 characters).');
      return;
    }
    if (!cleanEmail || !cleanEmail.includes('@')) {
      setFormError('Please enter a valid email address.');
      return;
    }
    if (localPassword.length < 8) {
      setFormError('Password must be at least 8 characters.');
      return;
    }
    if (localPassword !== localConfirmPassword) {
      setFormError('Passwords do not match.');
      return;
    }
    setSubmitting(true);
    try {
      const { session, error } = await localCitizenRegister({
        full_name: cleanName,
        email: cleanEmail,
        password: localPassword,
      });
      if (error || !session) {
        setFormError(error || 'Registration could not be completed.');
        return;
      }
      applyLocalSession(session);
      window.location.hash = '#/portal/intake';
    } catch {
      setFormError('Unable to reach the local registration service.');
    } finally {
      setSubmitting(false);
    }
  };

  if (localAuthEnabled) {
    return (
      <div className="max-w-[520px] mx-auto space-y-6">
        <div className="space-y-2">
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-[#17283E]">
            {copy.registerTitle}
          </h1>
          <p className="text-sm text-[#536170]">
            Local development mode — accounts are stored in your isolated local PostgreSQL database.
          </p>
          <p className="text-xs text-[#536170]">
            {copy.alreadyHaveAccount}{' '}
            <button
              type="button"
              onClick={onNavigateLogin}
              className="font-semibold text-[#17283E] underline underline-offset-2 hover:text-[#7D5D2E]"
            >
              {copy.signInLink}
            </button>
          </p>
        </div>
        <Surface className="p-6 sm:p-8 space-y-4">
          {formError && (
            <div role="alert" className="rounded-xl border border-[#B94B47]/40 bg-[#FCF3F2] px-4 py-3 text-sm text-[#9E3633] flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
              <span>{formError}</span>
            </div>
          )}
          <form onSubmit={handleLocalSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="local-reg-name" className="block text-sm font-medium text-[#17283E]">Full Name</label>
              <input id="local-reg-name" type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} className={inputCls()} placeholder="Aarav Sharma" />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="local-reg-email" className="block text-sm font-medium text-[#17283E]">Email Address</label>
              <input id="local-reg-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className={inputCls()} placeholder="citizen@example.local" />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="local-reg-password" className="block text-sm font-medium text-[#17283E]">Password</label>
              <input id="local-reg-password" type="password" required minLength={8} value={localPassword} onChange={(e) => setLocalPassword(e.target.value)} className={inputCls()} placeholder="Minimum 8 characters" />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="local-reg-confirm" className="block text-sm font-medium text-[#17283E]">Confirm Password</label>
              <input id="local-reg-confirm" type="password" required minLength={8} value={localConfirmPassword} onChange={(e) => setLocalConfirmPassword(e.target.value)} className={inputCls()} placeholder="Re-enter password" />
            </div>
            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? (
                <span className="inline-flex items-center gap-2"><Loader2 className="w-4 h-4 animate-spin" /> Creating account...</span>
              ) : (
                'Create Citizen Account'
              )}
            </Button>
          </form>
        </Surface>
      </div>
    );
  }

  return (
    <div className="max-w-[860px] mx-auto space-y-6">
      <div className="space-y-2">
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight text-[#17283E]">
          {copy.registerTitle}
        </h1>
        <p className="text-sm sm:text-base text-[#536170]">{copy.registerSubtitle}</p>
        <p className="text-xs text-[#536170]">
          {copy.alreadyHaveAccount}{' '}
          <button
            type="button"
            onClick={onNavigateLogin}
            className="font-semibold text-[#17283E] underline underline-offset-2 hover:text-[#7D5D2E]"
          >
            {copy.signInLink}
          </button>
        </p>
      </div>

      {formError && (
        <div
          role="alert"
          className="rounded-xl border border-[#B94B47]/40 bg-[#FCF3F2] px-4 py-3 text-sm text-[#9E3633] flex items-start gap-2.5"
        >
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
          <span>{formError}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="space-y-6">
        {/* SECTION A — Personal Details */}
        <Surface className="p-5 sm:p-7 space-y-5">
          <div className="flex items-center gap-2 border-b border-[#EAE6DE] pb-3">
            <User className="w-4 h-4 text-[#7D5D2E]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#17283E]">{copy.secATitle}</h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div>
              <label htmlFor="reg-full-name" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.fullNameLabel} <span className="text-[#9E3633]">*</span>
              </label>
              <input
                id="reg-full-name"
                type="text"
                required
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder={copy.fullNamePlaceholder}
                className={inputCls(fieldErrors.full_name)}
              />
              {fieldErrors.full_name && (
                <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.full_name}</p>
              )}
            </div>

            <div>
              <label htmlFor="reg-gender" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.genderLabel} <span className="text-[#9E3633]">*</span>
              </label>
              <select
                id="reg-gender"
                required
                value={gender}
                onChange={(e) => setGender(e.target.value as GenderOption | '')}
                className={inputCls(fieldErrors.gender)}
              >
                <option value="">Select {copy.genderLabel}</option>
                {copy.genderOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
              {fieldErrors.gender && (
                <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.gender}</p>
              )}
            </div>
          </div>
        </Surface>

        {/* SECTION B — Location and Address */}
        <Surface className="p-5 sm:p-7 space-y-5">
          <div className="flex items-center gap-2 border-b border-[#EAE6DE] pb-3">
            <MapPin className="w-4 h-4 text-[#7D5D2E]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#17283E]">{copy.secBTitle}</h2>
          </div>

          <div>
            <label htmlFor="reg-address" className="block text-sm font-medium text-[#17283E] mb-1.5">
              {copy.addressLabel} <span className="text-[#9E3633]">*</span>
            </label>
            <textarea
              id="reg-address"
              rows={2}
              required
              autoComplete="street-address"
              value={address}
              onChange={(e) => setAddress(e.target.value)}
              placeholder={copy.addressPlaceholder}
              className={inputCls(fieldErrors.address)}
            />
            {fieldErrors.address && (
              <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.address}</p>
            )}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label htmlFor="reg-country" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.countryLabel} <span className="text-[#9E3633]">*</span>
              </label>
              <select
                id="reg-country"
                value={countryCode}
                onChange={(e) => handleCountryChange(e.target.value)}
                className={inputCls(fieldErrors.country_code)}
              >
                {GEO_DATA.countries.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.name} ({c.code})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="reg-postal" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {selectedCountry.postal_label} <span className="text-[#9E3633]">*</span>
              </label>
              <input
                id="reg-postal"
                type="text"
                required
                autoComplete="postal-code"
                value={postalCode}
                onChange={(e) => setPostalCode(e.target.value)}
                placeholder={selectedCountry.postal_placeholder}
                className={inputCls(fieldErrors.postal_code)}
              />
              {fieldErrors.postal_code && (
                <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.postal_code}</p>
              )}
            </div>
          </div>

          {selectedCountry.requires_state_district && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
              <div>
                <label htmlFor="reg-state" className="block text-sm font-medium text-[#17283E] mb-1.5">
                  {copy.stateLabel} <span className="text-[#9E3633]">*</span>
                </label>
                <select
                  id="reg-state"
                  value={stateCode}
                  onChange={(e) => handleStateChange(e.target.value)}
                  className={inputCls(fieldErrors.state_code)}
                >
                  <option value="">{copy.selectState}</option>
                  {GEO_DATA.india_states.map((st) => (
                    <option key={st.code} value={st.code}>
                      {st.name} ({st.type})
                    </option>
                  ))}
                </select>
                {fieldErrors.state_code && (
                  <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.state_code}</p>
                )}
              </div>

              <div>
                <label htmlFor="reg-district" className="block text-sm font-medium text-[#17283E] mb-1.5">
                  {copy.districtLabel} <span className="text-[#9E3633]">*</span>
                </label>
                <select
                  id="reg-district"
                  value={districtCode}
                  disabled={!stateCode}
                  onChange={(e) => setDistrictCode(e.target.value)}
                  className={inputCls(fieldErrors.district_code)}
                >
                  <option value="">{copy.selectDistrict}</option>
                  {availableDistricts.map((dist) => (
                    <option key={dist} value={dist}>
                      {dist}
                    </option>
                  ))}
                </select>
                {fieldErrors.district_code && (
                  <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.district_code}</p>
                )}
              </div>
            </div>
          )}
        </Surface>

        {/* SECTION C — Contact and Verification Details */}
        <Surface className="p-5 sm:p-7 space-y-5">
          <div className="flex items-center gap-2 border-b border-[#EAE6DE] pb-3">
            <Mail className="w-4 h-4 text-[#7D5D2E]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#17283E]">{copy.secCTitle}</h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
            <div>
              <label htmlFor="reg-mobile" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.mobileLabel} <span className="text-[#9E3633]">*</span>
              </label>
              <div className="flex gap-2">
                <span className="inline-flex items-center px-3 rounded-xl border border-[#D4CEC3] bg-[#F4EFE6] text-sm font-mono text-[#17283E] shrink-0">
                  {mobileDial}
                </span>
                <input
                  id="reg-mobile"
                  type="tel"
                  required
                  autoComplete="tel-national"
                  value={mobileNumber}
                  onChange={(e) => setMobileNumber(e.target.value)}
                  placeholder={countryCode === 'IN' ? '9876543210' : 'Phone number'}
                  className={inputCls(fieldErrors.mobile_number)}
                />
              </div>
              <p className="mt-1.5 text-xs text-[#536170] flex items-start gap-1.5">
                <Info className="w-3.5 h-3.5 shrink-0 mt-0.5 text-[#7D5D2E]" aria-hidden="true" />
                <span>{copy.mobileContactOnlyNote}</span>
              </p>
              {fieldErrors.mobile_number && (
                <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.mobile_number}</p>
              )}
            </div>

            <div>
              <label htmlFor="reg-secondary-phone" className="block text-sm font-medium text-[#17283E] mb-1.5">
                {copy.secondaryPhoneLabel}{' '}
                <span className="text-xs font-normal text-[#5C6778]">({copy.optionalMark})</span>
              </label>
              <input
                id="reg-secondary-phone"
                type="tel"
                value={secondaryPhone}
                onChange={(e) => setSecondaryPhone(e.target.value)}
                placeholder={copy.secondaryPhonePlaceholder}
                className={inputCls(fieldErrors.secondary_phone)}
              />
              {fieldErrors.secondary_phone && (
                <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.secondary_phone}</p>
              )}
            </div>
          </div>

          <div>
            <label htmlFor="reg-email" className="block text-sm font-medium text-[#17283E] mb-1.5">
              {copy.emailLabel} <span className="text-[#9E3633]">*</span>
            </label>
            <input
              id="reg-email"
              type="email"
              required
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder={copy.emailPlaceholder}
              className={inputCls(fieldErrors.email)}
            />
            <p className="mt-1.5 text-xs text-[#536170]">{copy.emailActivationNote}</p>
            {fieldErrors.email && (
              <p className="mt-1 text-xs text-[#9E3633]">{fieldErrors.email}</p>
            )}
          </div>
        </Surface>

        {/* SECTION D — Account Activation & Security (ALTCHA) */}
        <Surface className="p-5 sm:p-7 space-y-5">
          <div className="flex items-center gap-2 border-b border-[#EAE6DE] pb-3">
            <Lock className="w-4 h-4 text-[#7D5D2E]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[#17283E]">{copy.secDTitle}</h2>
          </div>

          <div className="space-y-3">
            <div>
              <p className="text-sm font-medium text-[#17283E] flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-[#7D5D2E]" aria-hidden="true" />
                <span>{copy.altchaTitle}</span>
              </p>
              <p className="text-xs text-[#536170] mt-0.5">{copy.altchaHelp}</p>
            </div>

            <div className="rounded-xl border border-[#E2DDD3] bg-[#F8F7F3] p-3">
              {React.createElement('altcha-widget', {
                ref: widgetRef,
                challenge: '/api/v1/citizen/auth/altcha/challenge',
                hidefooter: true,
              })}
            </div>

            {altchaState === 'verifying' && (
              <p className="text-xs text-[#536170] flex items-center gap-1.5">
                <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                <span>{copy.altchaVerifying}</span>
              </p>
            )}
            {altchaState === 'verified' && (
              <p className="text-xs text-[#1E6354] flex items-center gap-1.5 font-medium">
                <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>{copy.altchaVerified}</span>
              </p>
            )}
            {(altchaState === 'error' || fieldErrors.altcha_payload) && (
              <p className="text-xs text-[#9E3633]">
                {fieldErrors.altcha_payload || copy.altchaError}
              </p>
            )}
          </div>

          <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <Button
              type="submit"
              disabled={submitting}
              className="w-full sm:w-auto min-h-[46px]"
            >
              {submitting ? (
                <span className="inline-flex items-center gap-2">
                  <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                  <span>{copy.submittingRegister}</span>
                </span>
              ) : (
                copy.submitRegisterBtn
              )}
            </Button>
          </div>
        </Surface>
      </form>
    </div>
  );
};
