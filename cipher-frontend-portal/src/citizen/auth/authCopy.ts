import { LanguageCode } from '../../types/cipher';

export interface AuthLocaleCopy {
  portalEyebrow: string;
  backHome: string;
  helpLink: string;
  // Login
  identityHeadline: string;
  identitySubtitle: string;
  loginTitle: string;
  loginSubtitle: string;
  emailLabel: string;
  emailPlaceholder: string;
  passwordLabel: string;
  passwordPlaceholder: string;
  showPassword: string;
  hidePassword: string;
  rememberSessionNote: string;
  loginBtn: string;
  loggingIn: string;
  forgotPasswordLink: string;
  noAccountPrompt: string;
  createAccountLink: string;
  unverifiedBanner: string;
  resendActivationBtn: string;
  // Register
  registerTitle: string;
  registerSubtitle: string;
  alreadyHaveAccount: string;
  signInLink: string;
  secATitle: string;
  secBTitle: string;
  secCTitle: string;
  secDTitle: string;
  fullNameLabel: string;
  fullNamePlaceholder: string;
  genderLabel: string;
  genderOptions: { value: 'Male' | 'Female' | 'Transgender'; label: string }[];
  addressLabel: string;
  addressPlaceholder: string;
  countryLabel: string;
  stateLabel: string;
  selectState: string;
  districtLabel: string;
  selectDistrict: string;
  mobileLabel: string;
  secondaryPhoneLabel: string;
  secondaryPhonePlaceholder: string;
  mobileContactOnlyNote: string;
  emailActivationNote: string;
  altchaTitle: string;
  altchaHelp: string;
  altchaVerifying: string;
  altchaVerified: string;
  altchaError: string;
  submitRegisterBtn: string;
  submittingRegister: string;
  // Pending / Activation / Reset
  pendingTitle: string;
  pendingBody: string;
  activateTitle: string;
  activateSubtitle: string;
  newPasswordLabel: string;
  confirmPasswordLabel: string;
  setPasswordBtn: string;
  settingPassword: string;
  activationSuccessTitle: string;
  activationSuccessBody: string;
  continuePortalBtn: string;
  invalidLinkTitle: string;
  invalidLinkBody: string;
  forgotTitle: string;
  forgotSubtitle: string;
  sendResetBtn: string;
  resetTitle: string;
  resetSubtitle: string;
  updatePasswordBtn: string;
  backToLoginBtn: string;
  requiredMark: string;
  optionalMark: string;
}

export const AUTH_COPY: Record<LanguageCode, AuthLocaleCopy> = {
  en: {
    portalEyebrow: 'CIPHER CITIZEN PORTAL',
    backHome: 'Back to Home',
    helpLink: 'Help & 112',
    identityHeadline: 'Your voice matters.',
    identitySubtitle: 'A simpler way to be heard.',
    loginTitle: 'Welcome back.',
    loginSubtitle: 'Sign in to your citizen account.',
    emailLabel: 'Email address',
    emailPlaceholder: 'Enter your email address',
    passwordLabel: 'Password',
    passwordPlaceholder: 'Enter your password',
    showPassword: 'Show',
    hidePassword: 'Hide',
    rememberSessionNote: 'Your session stays active in this browser until you sign out.',
    loginBtn: 'Sign in',
    loggingIn: 'Signing in...',
    forgotPasswordLink: 'Forgot password?',
    noAccountPrompt: 'New to CIPHER?',
    createAccountLink: 'Create an account',
    unverifiedBanner: 'Your email address has not been activated yet. Please click the activation link in your inbox or request a new link below.',
    resendActivationBtn: 'Resend activation email',
    registerTitle: 'Create your CIPHER citizen account',
    registerSubtitle: 'Register once with verified email activation. No SMS OTP is required.',
    alreadyHaveAccount: 'Already have an activated account?',
    signInLink: 'Sign in',
    secATitle: 'Section A — Personal Details',
    secBTitle: 'Section B — Location and Address',
    secCTitle: 'Section C — Contact and Email Activation',
    secDTitle: 'Section D — Account Activation & Security',
    fullNameLabel: 'Full Name',
    fullNamePlaceholder: 'Enter your full name (any Indian or Latin script)',
    genderLabel: 'Gender',
    genderOptions: [
      { value: 'Male', label: 'Male' },
      { value: 'Female', label: 'Female' },
      { value: 'Transgender', label: 'Transgender' },
    ],
    addressLabel: 'Residential Address',
    addressPlaceholder: 'House / Flat no., Street, Locality, Landmark',
    countryLabel: 'Country',
    stateLabel: 'State / Union Territory',
    selectState: 'Select State / UT',
    districtLabel: 'District',
    selectDistrict: 'Select District',
    mobileLabel: 'Mobile Number',
    secondaryPhoneLabel: 'Secondary / Landline Phone',
    secondaryPhonePlaceholder: 'Optional landline or alternate number',
    mobileContactOnlyNote: 'Collected for official contact purposes only. CIPHER does not verify mobile numbers via SMS OTP.',
    emailActivationNote: 'Used as your unique account identity. We will send an activation link to this email to set your password.',
    altchaTitle: 'Human & Bot Protection (ALTCHA)',
    altchaHelp: 'Complete the privacy-preserving proof-of-work verification before submitting your registration.',
    altchaVerifying: 'Verifying proof-of-work challenge...',
    altchaVerified: 'Verification complete.',
    altchaError: 'Verification failed or expired. Please retry.',
    submitRegisterBtn: 'Register & Send Activation Email',
    submittingRegister: 'Creating account & sending activation email...',
    pendingTitle: 'Check your email to activate your account',
    pendingBody: 'If your email is eligible, CIPHER has sent an account activation link. Open the link in your inbox to verify your email and set your password.',
    activateTitle: 'Activate account & set your password',
    activateSubtitle: 'Your email link is verified. Choose a strong password to complete activation.',
    newPasswordLabel: 'Create Password',
    confirmPasswordLabel: 'Confirm Password',
    setPasswordBtn: 'Complete Activation & Set Password',
    settingPassword: 'Activating account...',
    activationSuccessTitle: 'Account activated successfully',
    activationSuccessBody: 'Your CIPHER Citizen Portal account is now active and your profile is secured.',
    continuePortalBtn: 'Continue to Citizen Portal',
    invalidLinkTitle: 'Activation link is invalid or expired',
    invalidLinkBody: 'This activation link may have expired or already been used. Enter your email below to request a fresh activation link.',
    forgotTitle: 'Recover your password',
    forgotSubtitle: 'Enter your registered email address to receive a password-reset link.',
    sendResetBtn: 'Send Password Reset Link',
    resetTitle: 'Set a new password',
    resetSubtitle: 'Enter and confirm your new CIPHER Citizen Portal password.',
    updatePasswordBtn: 'Update Password',
    backToLoginBtn: 'Return to Sign In',
    requiredMark: 'Required',
    optionalMark: 'Optional',
  },
  hi: {
    portalEyebrow: 'CIPHER नागरिक पोर्टल',
    backHome: 'होम पर वापस जाएँ',
    helpLink: 'सहायता और 112',
    identityHeadline: 'आपकी आवाज़ मायने रखती है।',
    identitySubtitle: 'अपनी बात रखने का एक सरल तरीका।',
    loginTitle: 'स्वागत है।',
    loginSubtitle: 'अपने नागरिक खाते में साइन इन करें।',
    emailLabel: 'ईमेल पता',
    emailPlaceholder: 'अपना ईमेल पता दर्ज करें',
    passwordLabel: 'पासवर्ड',
    passwordPlaceholder: 'अपना पासवर्ड दर्ज करें',
    showPassword: 'दिखाएँ',
    hidePassword: 'छिपाएँ',
    rememberSessionNote: 'साइन आउट करने तक आपका सत्र इस ब्राउज़र में सक्रिय रहेगा।',
    loginBtn: 'साइन इन करें',
    loggingIn: 'साइन इन हो रहा है...',
    forgotPasswordLink: 'पासवर्ड भूल गए?',
    noAccountPrompt: 'CIPHER पर नए हैं?',
    createAccountLink: 'नया खाता बनाएँ',
    unverifiedBanner: 'आपका ईमेल अभी सक्रिय नहीं हुआ है। कृपया अपने इनबॉक्स में भेजे गए सक्रियण लिंक पर क्लिक करें।',
    resendActivationBtn: 'सक्रियण ईमेल पुनः भेजें',
    registerTitle: 'अपना CIPHER नागरिक खाता बनाएँ',
    registerSubtitle: 'सत्यापित ईमेल सक्रियण के साथ पंजीकरण करें। SMS OTP की आवश्यकता नहीं है।',
    alreadyHaveAccount: 'क्या आपका खाता पहले से सक्रिय है?',
    signInLink: 'साइन इन करें',
    secATitle: 'अनुभाग A — व्यक्तिगत विवरण',
    secBTitle: 'अनुभाग B — स्थान और पता',
    secCTitle: 'अनुभाग C — संपर्क और ईमेल सक्रियण',
    secDTitle: 'अनुभाग D — खाता सक्रियण और सुरक्षा',
    fullNameLabel: 'पूरा नाम',
    fullNamePlaceholder: 'अपना पूरा नाम लिखें (किसी भी भारतीय या अंग्रेज़ी लिपि में)',
    genderLabel: 'लिंग',
    genderOptions: [
      { value: 'Male', label: 'पुरुष (Male)' },
      { value: 'Female', label: 'महिला (Female)' },
      { value: 'Transgender', label: 'ट्रांसजेंडर (Transgender)' },
    ],
    addressLabel: 'आवासीय पता',
    addressPlaceholder: 'मकान नं., गली, मोहल्ला, नज़दीकी पहचान',
    countryLabel: 'देश',
    stateLabel: 'राज्य / केंद्र शासित प्रदेश',
    selectState: 'राज्य / केंद्र शासित प्रदेश चुनें',
    districtLabel: 'ज़िला',
    selectDistrict: 'ज़िला चुनें',
    mobileLabel: 'मोबाइल नंबर',
    secondaryPhoneLabel: 'वैकल्पिक / लैंडलाइन नंबर',
    secondaryPhonePlaceholder: 'वैकल्पिक फ़ोन नंबर',
    mobileContactOnlyNote: 'केवल संपर्क के उद्देश्य से लिया गया है। मोबाइल नंबर का SMS OTP सत्यापन नहीं किया जाता है।',
    emailActivationNote: 'यह आपकी विशिष्ट खाता पहचान है। पासवर्ड सेट करने के लिए इस ईमेल पर सक्रियण लिंक भेजा जाएगा।',
    altchaTitle: 'मानव सत्यापन (ALTCHA)',
    altchaHelp: 'पंजीकरण सबमिट करने से पहले ALTCHA सत्यापन पूरा करें।',
    altchaVerifying: 'सत्यापन जाँच चल रही है...',
    altchaVerified: 'सत्यापन पूर्ण।',
    altchaError: 'सत्यापन विफल या समाप्त। कृपया पुनः प्रयास करें।',
    submitRegisterBtn: 'पंजीकरण करें और सक्रियण ईमेल भेजें',
    submittingRegister: 'खाता बनाया जा रहा है...',
    pendingTitle: 'खाता सक्रिय करने के लिए अपना ईमेल जांचें',
    pendingBody: 'यदि आपका ईमेल पात्र है, तो CIPHER ने सक्रियण लिंक भेजा है। पासवर्ड सेट करने के लिए लिंक खोलें।',
    activateTitle: 'खाता सक्रिय करें और पासवर्ड सेट करें',
    activateSubtitle: 'आपका ईमेल लिंक सत्यापित है। एक मजबूत पासवर्ड चुनें।',
    newPasswordLabel: 'नया पासवर्ड बनाएँ',
    confirmPasswordLabel: 'पासवर्ड की पुष्टि करें',
    setPasswordBtn: 'सक्रियण पूर्ण करें और पासवर्ड सेट करें',
    settingPassword: 'खाता सक्रिय हो रहा है...',
    activationSuccessTitle: 'खाता सफलतापूर्वक सक्रिय हुआ',
    activationSuccessBody: 'आपका CIPHER नागरिक पोर्टल खाता अब सक्रिय है।',
    continuePortalBtn: 'नागरिक पोर्टल पर जाएँ',
    invalidLinkTitle: 'सक्रियण लिंक अमान्य या समाप्त हो गया है',
    invalidLinkBody: 'यह लिंक समाप्त हो गया है या पहले ही उपयोग किया जा चुका है। नया लिंक प्राप्त करने के लिए ईमेल दर्ज करें।',
    forgotTitle: 'पासवर्ड पुनर्प्राप्त करें',
    forgotSubtitle: 'पासवर्ड रीसेट लिंक प्राप्त करने के लिए अपना पंजीकृत ईमेल दर्ज करें।',
    sendResetBtn: 'पासवर्ड रीसेट लिंक भेजें',
    resetTitle: 'नया पासवर्ड सेट करें',
    resetSubtitle: 'अपना नया पासवर्ड दर्ज करें और पुष्टि करें।',
    updatePasswordBtn: 'पासवर्ड अपडेट करें',
    backToLoginBtn: 'साइन इन पर वापस जाएँ',
    requiredMark: 'आवश्यक',
    optionalMark: 'वैकल्पिक',
  },
  mr: {
    portalEyebrow: 'CIPHER नागरिक पोर्टल',
    backHome: 'मुख्यपृष्ठावर जा',
    helpLink: 'मदत आणि 112',
    identityHeadline: 'तुमचा आवाज महत्त्वाचा आहे.',
    identitySubtitle: 'तुमचे म्हणणे मांडण्याचा एक सोपा मार्ग.',
    loginTitle: 'पुन्हा स्वागत आहे.',
    loginSubtitle: 'तुमच्या नागरिक खात्यात साइन इन करा.',
    emailLabel: 'ईमेल पत्ता',
    emailPlaceholder: 'तुमचा ईमेल पत्ता प्रविष्ट करा',
    passwordLabel: 'पासवर्ड',
    passwordPlaceholder: 'तुमचा पासवर्ड प्रविष्ट करा',
    showPassword: 'दाखवा',
    hidePassword: 'लपवा',
    rememberSessionNote: 'साइन आउट करेपर्यंत तुमचे सत्र या ब्राउझरमध्ये सक्रिय राहील.',
    loginBtn: 'साइन इन करा',
    loggingIn: 'साइन इन होत आहे...',
    forgotPasswordLink: 'पासवर्ड विसरलात?',
    noAccountPrompt: 'CIPHER वर नवीन आहात?',
    createAccountLink: 'नवीन खाते तयार करा',
    unverifiedBanner: 'तुमचा ईमेल अद्याप सक्रिय झालेला नाही. कृपया इनबॉक्समधील सक्रियण लिंकवर क्लिक करा.',
    resendActivationBtn: 'सक्रियण ईमेल पुन्हा पाठवा',
    registerTitle: 'तुमचे CIPHER नागरिक खाते तयार करा',
    registerSubtitle: 'ईमेल सक्रियणासह नोंदणी करा. SMS OTP ची आवश्यकता नाही.',
    alreadyHaveAccount: 'तुमचे खाते आधीच सक्रिय आहे का?',
    signInLink: 'साइन इन करा',
    secATitle: 'विभाग A — वैयक्तिक तपशील',
    secBTitle: 'विभाग B — स्थान आणि पत्ता',
    secCTitle: 'विभाग C — संपर्क आणि ईमेल सक्रियण',
    secDTitle: 'विभाग D — खाते सक्रियण आणि सुरक्षा',
    fullNameLabel: 'पूर्ण नाव',
    fullNamePlaceholder: 'तुमचे पूर्ण नाव लिहा (मराठी किंवा इंग्रजीमध्ये)',
    genderLabel: 'लिंग',
    genderOptions: [
      { value: 'Male', label: 'पुरुष (Male)' },
      { value: 'Female', label: 'महिला (Female)' },
      { value: 'Transgender', label: 'ट्रान्सजेंडर (Transgender)' },
    ],
    addressLabel: 'निवासी पत्ता',
    addressPlaceholder: 'घर क्र., रस्ता, परिसर, जवळची खूण',
    countryLabel: 'देश',
    stateLabel: 'राज्य / केंद्रशासित प्रदेश',
    selectState: 'राज्य / केंद्रशासित प्रदेश निवडा',
    districtLabel: 'जिल्हा',
    selectDistrict: 'जिल्हा निवडा',
    mobileLabel: 'मोबाईल क्रमांक',
    secondaryPhoneLabel: 'पर्यायी / लँडलाइन क्रमांक',
    secondaryPhonePlaceholder: 'पर्यायी फोन क्रमांक',
    mobileContactOnlyNote: 'केवळ संपर्कासाठी घेतलेला आहे. मोबाईल क्रमांकाची SMS OTP पडताळणी केली जात नाही.',
    emailActivationNote: 'ही तुमची अधिकृत खाते ओळख आहे. पासवर्ड सेट करण्यासाठी या ईमेलवर सक्रियण लिंक पाठवली जाईल.',
    altchaTitle: 'मानवी पडताळणी (ALTCHA)',
    altchaHelp: 'नोंदणी सबमिट करण्यापूर्वी ALTCHA पडताळणी पूर्ण करा.',
    altchaVerifying: 'पडताळणी सुरू आहे...',
    altchaVerified: 'पडताळणी पूर्ण झाली.',
    altchaError: 'पडताळणी अयशस्वी किंवा कालबाह्य झाली. कृपया पुन्हा प्रयत्न करा.',
    submitRegisterBtn: 'नोंदणी करा आणि सक्रियण ईमेल पाठवा',
    submittingRegister: 'खाते तयार होत आहे...',
    pendingTitle: 'खाते सक्रिय करण्यासाठी तुमचा ईमेल तपासा',
    pendingBody: 'तुमचा ईमेल पात्र असल्यास CIPHER ने सक्रियण लिंक पाठवली आहे. पासवर्ड सेट करण्यासाठी लिंक उघडा.',
    activateTitle: 'खाते सक्रिय करा आणि पासवर्ड सेट करा',
    activateSubtitle: 'तुमची ईमेल लिंक सत्यापित झाली आहे. मजबूत पासवर्ड निवडा.',
    newPasswordLabel: 'नवीन पासवर्ड तयार करा',
    confirmPasswordLabel: 'पासवर्डची पुष्टी करा',
    setPasswordBtn: 'सक्रियण पूर्ण करा आणि पासवर्ड सेट करा',
    settingPassword: 'खाते सक्रिय होत आहे...',
    activationSuccessTitle: 'खाते यशस्वीरित्या सक्रिय झाले',
    activationSuccessBody: 'तुमचे CIPHER नागरिक पोर्टल खाते आता सक्रिय आहे.',
    continuePortalBtn: 'नागरिक पोर्टलवर जा',
    invalidLinkTitle: 'सक्रियण लिंक अवैध किंवा कालबाह्य आहे',
    invalidLinkBody: 'ही लिंक कालबाह्य झाली आहे किंवा आधीच वापरली गेली आहे. नवीन लिंकसाठी ईमेल प्रविष्ट करा.',
    forgotTitle: 'पासवर्ड पुनर्प्राप्त करा',
    forgotSubtitle: 'पासवर्ड रीसेट लिंक मिळवण्यासाठी तुमचा नोंदणीकृत ईमेल प्रविष्ट करा.',
    sendResetBtn: 'पासवर्ड रीसेट लिंक पाठवा',
    resetTitle: 'नवीन पासवर्ड सेट करा',
    resetSubtitle: 'तुमचा नवीन पासवर्ड प्रविष्ट करा आणि पुष्टी करा.',
    updatePasswordBtn: 'पासवर्ड अपडेट करा',
    backToLoginBtn: 'साइन इनवर परत जा',
    requiredMark: 'आवश्यक',
    optionalMark: 'पर्यायी',
  },
};
