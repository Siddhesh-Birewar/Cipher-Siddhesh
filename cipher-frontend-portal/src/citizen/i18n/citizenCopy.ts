import { LanguageCode } from '../../types/cipher';

export interface CitizenPortalCopy {
  shell: {
    portalLabel: string;
    workspaceSectionLabel: string;
    newReport: string;
    expandSidebar: string;
    collapseSidebar: string;
    openMenu: string;
    closeMenu: string;
    homeNav: string;
    grievancesNav: string;
    updatesNav: string;
    updatesUnavailableAria: string;
    conversationsHeading: string;
    conversationsUnavailable: string;
    helpNav: string;
    accountNav: string;
    signOutNav: string;
    signingOutNav: string;
    workspaceTitles: {
      conversation: string;
      grievances: string;
      caseDetail: string;
      updates: string;
      help: string;
      profile: string;
      notFound: string;
    };
    reviewDraftButton: string;
    draftActiveTag: string;
    selectLanguage: string;
    returnToLandingAria: string;
    searchConversationsAria: string;
    searchConversationsPlaceholder: string;
    clearSearchAria: string;
    noMatchingConversations: string;
    searchLimitNote: string;
    newConversationFallback: string;
    noSavedDrafts: string;
    deleteConversationAction: string;
    conversationActionsAria: string;
    updatesNewAria: string;
    backToGrievances: string;
    dateGroups: {
      today: string;
      yesterday: string;
      previous7Days: string;
      older: string;
      undated: string;
    };
    draftStatus: {
      saving: string;
      saved: string;
      unsaved: string;
      paused: string;
      error: string;
      checkingSubmission: string;
    };
  };
  welcome: {
    eyebrow: string;
    headline: string;
    subtitle: string;
    offlineNotice: string;
    offlineCompact: string;
    howToReport: string;
    trackGrievance: string;
    getAssistance: string;
    reassurance: string;
    emergencyLabel: string;
  };
  composer: {
    inputLabel: string;
    placeholder: string;
    localHint: string;
    connectedHint: string;
    addAttachmentAria: string;
    voiceAria: string;
    sendLocalAria: string;
    sendOnlineAria: string;
    removeAttachmentAria: string;
    localChipStatus: string;
    modeOnlineLabel: string;
    modeOfflineLabel: string;
    switchToOfflineAria: string;
    switchToOnlineAria: string;
    offlineModeUnavailableAria: string;
    onlineModeUnavailableAria: string;
  };
  conversation: {
    citizenBadgeLocal: string;
    citizenBadgeVoice: string;
    citizenStatementAria: string;
    conversationLogAria: string;
    removedAttachmentLabel: string;
    msgSending: string;
    msgAcknowledged: string;
    msgProcessing: string;
    msgCompleted: string;
    msgFailed: string;
    msgUncertain: string;
    msgCancelled: string;
    linkedFilesLabel: string;
    offlineNoticeTitle: string;
    offlineNoticeBody: string;
    openReviewAction: string;
    scrollToLatest: string;
    sessionNotice: string;
  };
  surfaces: {
    closeSurface: string;
    addFilesAction: string;
    addFilesDesc: string;
    addImagesAction: string;
    addImagesDesc: string;
    recordVoiceAction: string;
    recordVoiceDesc: string;
    voiceEyebrow: string;
    voiceTitle: string;
    voiceRequesting: string;
    voicePaused: string;
    voiceFinalizing: string;
    voiceListenHeading: string;
    voiceEditInvalidatedNote: string;
    voiceUnavailableNote: string;
    evidenceEyebrow: string;
    evidenceTitle: string;
    evidenceSubtitle: string;
    evidenceUnavailableNote: string;
    reviewEyebrow: string;
    reviewTitle: string;
    doneStaging: string;
    processingModeHeading: string;
    onlineModeLabel: string;
    onlineModeDesc: string;
    offlineModeLabel: string;
    offlineModeDesc: string;
  };
  dialogs: {
    leaveTitle: string;
    leaveBody: string;
    leaveConfirm: string;
    leaveCancel: string;
    newReportTitle: string;
    newReportBody: string;
    newReportConfirm: string;
    newReportCancel: string;
    signOutTitle: string;
    signOutBody: string;
    signOutConfirm: string;
    signOutCancel: string;
    signOutError: string;
  };
  pages: {
    grievancesTitle: string;
    grievancesSubtitle: string;
    grievancesUnavailableTitle: string;
    grievancesUnavailableBody: string;
    updatesTitle: string;
    updatesSubtitle: string;
    updatesUnavailableTitle: string;
    updatesUnavailableBody: string;
    helpTitle: string;
    helpSubtitle: string;
    helpEmergencyTitle: string;
    helpEmergencyBody: string;
    helpDialLabel: string;
    helpFaqHeading: string;
    helpFaqs: { q: string; a: string }[];
    accountTitle: string;
    accountSubtitle: string;
    notFoundTitle: string;
    returnHome: string;
  };
  review: {
    docEyebrow: string;
    localDraftIdLabel: string;
    unavailableTitle: string;
    unavailableBody: string;
    submissionPreventedTitle: string;
    submissionUncertainTitle: string;
    registrationFailedTitle: string;
    correlationIdLabel: string;
    section1Eyebrow: string;
    section1Title: string;
    editSummary: string;
    incidentDescriptionLabel: string;
    cancel: string;
    saveSummary: string;
    noDescriptionYet: string;
    section2Eyebrow: string;
    section2Title: string;
    markStatementsReviewed: string;
    unreviewedNoticeSingular: string;
    unreviewedNoticePlural: string;
    noStatementsYet: string;
    statementPrefix: string;
    reviewedVoiceTag: string;
    appendAction: string;
    includedReviewedBadge: string;
    additionalBadge: string;
    section3Eyebrow: string;
    section3Title: string;
    manageFiles: string;
    noFilesSelected: string;
    localOnlyBadge: string;
    section4Eyebrow: string;
    smsUpdates: string;
    whatsappUpdates: string;
    emailUpdates: string;
    classificationLabel: string;
    classificationUnavailable: string;
    firNotice: string;
    confirmCheckboxDesc: string;
    confirmValidationHint: string;
    confirmationInvalidatedNotice: string;
    exportLocalDraft: string;
    exportedLocalDraft: string;
    discardDraft: string;
    submissionUnavailableBtn: string;
    registeredBadge: string;
    statusLabel: string;
    departmentLabel: string;
    pendingAssignment: string;
    closeBtn: string;
    discardDialogTitle: string;
    discardDialogBody: string;
    discardDialogConfirm: string;
    discardDialogCancel: string;
    formalReviewEyebrow: string;
    formalReviewTitle: string;
    formalReviewSubtitle: string;
    statusReviewedLocally: string;
    statusChangesRequireReview: string;
    statusLocalDraft: string;
    statusRegistrationUnavailable: string;
    section4ContactEyebrow: string;
    section4ContactTitle: string;
    contactChannelUnverifiedNote: string;
    contactNoneSelected: string;
    section5Eyebrow: string;
    section5Title: string;
    reqLocalHeading: string;
    reqBackendHeading: string;
    reqInfoHeading: string;
    reqMissingNarrative: string;
    reqBackendUnavailable: string;
    reqTabMemoryDisclosure: string;
    reqLocalReviewNotSubmission: string;
    section6Eyebrow: string;
    section6Title: string;
    confirmationCheckboxLabel: string;
    reviewedLocallyStatus: string;
    confirmLocalReviewHint: string;
    viewInConversationAction: string;
    localFileNotUploaded: string;
    narrativeConflictNotice: string;
    narrativeConflictKeep: string;
    narrativeConflictLoadLatest: string;
    submittingTitle: string;
    submittingBody: string;
    uncertainTitle: string;
    uncertainBody: string;
    reconcilingTitle: string;
    reconciliationUnavailableNote: string;
    reconcileAction: string;
    receiptEyebrow: string;
    receiptHeading: string;
    receiptSubtitle: string;
    referenceLabel: string;
    copyRefBtn: string;
    copiedRefBtn: string;
    copyRefFailed: string;
    registeredAtLabel: string;
    startNewReportBtn: string;
    receiptNonFirNote: string;
    receiptSealNote: string;
    viewGrievanceBtn: string;
    viewGrievanceUnavailableNote: string;
  };
  evidence: {
    replaceFileAria: string;
    dismiss: string;
    selectFilesAria: string;
    selectImagesPrompt: string;
    selectAllFilesPrompt: string;
    limitAndRejectedHint: string;
    chooseFiles: string;
    locallySelectedHeading: string;
    selectedLocallyMeta: string;
    localOnlyBadge: string;
    linkedToStatementBadge: string;
    replaceFileTitle: string;
    removeFileTitle: string;
    fileDescAriaPrefix: string;
    fileDescPlaceholder: string;
    emptyTitle: string;
    emptyBody: string;
    metadataDateAdded: string;
    metadataLastModified: string;
    metadataTypeLabel: string;
    metadataSizeLabel: string;
    localOnlyStatus: string;
    checksumLabel: string;
    checksumComputeBtn: string;
    checksumComputing: string;
    checksumTooLarge: string;
    checksumUnsupported: string;
    checksumNote: string;
    descLabel: string;
    descEditBtn: string;
    descSaveBtn: string;
    descCancelBtn: string;
    descEmpty: string;
    assocHeading: string;
    assocGrievanceLabel: string;
    assocStatementsEmpty: string;
    assocStatementPrefix: string;
    replacementHistoryHeading: string;
    replacementHistoryNote: string;
    replacedFromPrefix: string;
    removeConfirmTitle: string;
    removeConfirmBody: string;
    removeConfirmBtn: string;
    removeCancelBtn: string;
    inspectAriaPrefix: string;
    zoomInAria: string;
    zoomOutAria: string;
    zoomResetAria: string;
    fitViewLabel: string;
    previewUnavailable: string;
    previewDecodeError: string;
    textPreviewTruncated: string;
    loadingTextPreview: string;
  };
  voice: {
    languageLabel: string;
    voiceLangGroupAria: string;
    startRecordingAria: string;
    stopRecordingAria: string;
    resumeRecordingAria: string;
    startRecordingBtn: string;
    pauseBtn: string;
    resumeBtn: string;
    stopAndReviewBtn: string;
    discardBtn: string;
    browserSpeechOptInLabel: string;
    browserSpeechOptInDesc: string;
    recordedAudioHeading: string;
    noPlayableAudio: string;
    writtenStatementLabel: string;
    originBrowserSpeech: string;
    originCitizenCorrected: string;
    originManual: string;
    originNotConfirmed: string;
    transcriptPlaceholder: string;
    confirmedOnlyNote: string;
    existingDescriptionLegend: string;
    applyStatementOnly: string;
    applyAppendBelow: string;
    confirmCheckboxLabel: string;
    voiceInputLabel: string;
    statusListening: string;
    statusProcessing: string;
    statusCompleted: string;
    instructionListening: string;
    instructionPaused: string;
    instructionProcessing: string;
    instructionError: string;
    discardConfirmTitle: string;
    discardConfirmBody: string;
    discardConfirmAction: string;
  };
  document: {
    accessButtonLabel: string;
    accessButtonAriaOpen: string;
    accessButtonAriaClosed: string;
    unseenUpdateLabel: string;
    eyebrow: string;
    title: string;
    notSubmittedNote: string;
    closePanelAria: string;
    statusLocalDraft: string;
    statusChangesRequireReview: string;
    statusReviewedLocally: string;
    sec1Eyebrow: string;
    sec1Title: string;
    narrativeProvenanceEdited: string;
    narrativeProvenanceFromStatements: string;
    narrativeEmpty: string;
    editBtn: string;
    saveBtn: string;
    cancelBtn: string;
    narrativeInputLabel: string;
    conflictNotice: string;
    conflictKeepMine: string;
    conflictLoadLatest: string;
    sec2Eyebrow: string;
    sec2Title: string;
    statementsEmpty: string;
    modalityWritten: string;
    modalityVoice: string;
    showMore: string;
    showLess: string;
    viewInConversation: string;
    appendToNarrative: string;
    incorporatedBadge: string;
    unreviewedBadge: string;
    removedFilesPrefix: string;
    sec3Eyebrow: string;
    sec3Title: string;
    evidenceEmpty: string;
    manageEvidenceBtn: string;
    linkedToStatementPrefix: string;
    unassignedEvidence: string;
    replacedPreviousPrefix: string;
    localOnlyStatus: string;
    sec4Eyebrow: string;
    sec4Title: string;
    reqMissingNarrative: string;
    reqUnreviewedSingular: string;
    reqUnreviewedPlural: string;
    reqConfirmationInvalidated: string;
    reqConfirmationNeeded: string;
    reqConfirmedLocally: string;
    reqSubmissionUnavailable: string;
    contactPrefsHeading: string;
    openReviewBtn: string;
    exportDraftBtn: string;
    exportedDraftBtn: string;
    announceAvailable: string;
    announceStatementAdded: string;
    announceNarrativeUpdated: string;
    announceEvidenceUpdated: string;
    announceReviewUpdated: string;
    overlayDialogTitle: string;
    returnToConversation: string;
  };
  cases: {
    states: {
      unauthenticatedTitle: string;
      forbiddenTitle: string;
    };
    library: {
      eyebrow: string;
      loadingTitle: string;
      loadingBody: string;
      errorTitle: string;
      queryErrorBody: string;
      malformedResponse: string;
      emptyTitle: string;
      emptyBody: string;
      staleNotice: string;
      searchPlaceholder: string;
      sortLabel: string;
      sortNewest: string;
      sortOldest: string;
      localFilterScopeNote: string;
      noFilterMatchesTitle: string;
      noFilterMatchesBody: string;
      clearSearchBtn: string;
      openCaseAction: string;
      loadMoreBtn: string;
      loadingMoreBtn: string;
      localDraftBadge: string;
      inspectDraftBtn: string;
      localDraftNote: string;
    };
    workspace: {
      eyebrow: string;
      backToLibrary: string;
      refreshBtn: string;
      refreshingBtn: string;
      retryBtn: string;
      untitledHeading: string;
      copyBtn: string;
      copiedBtn: string;
      copyFailedNote: string;
      registeredAtLabel: string;
      departmentLabel: string;
      departmentUndisclosed: string;
      categoryLabel: string;
      categoryUndisclosed: string;
      locationLabel: string;
      loadingTitle: string;
      loadingBody: string;
      unavailableTitle: string;
      errorTitle: string;
      caseNotFoundTitle: string;
      caseNotFoundBody: string;
      malformedResponse: string;
      staleNotice: string;
      invalidReferenceTitle: string;
      invalidReferenceBody: string;
      localDraftRouteTitle: string;
      localDraftRouteBody: string;
      sectionTabsAria: string;
      tabOverview: string;
      tabJourney: string;
      tabEvidence: string;
      tabCommunication: string;
      tabResolution: string;
      narrativeEyebrow: string;
      narrativeHeading: string;
      readOnlyRecordBadge: string;
      nonFirDisclosure: string;
      evidenceCountSuffix: string;
      seeEvidenceTabNote: string;
      openEvidenceTabBtn: string;
      commsCountSuffix: string;
      seeCommsTabNote: string;
      openCommsTabBtn: string;
      lazyLoading: string;
    };
    journey: {
      eyebrow: string;
      heading: string;
      subtitle: string;
      loadingTitle: string;
      loadingBody: string;
      unavailableTitle: string;
      errorTitle: string;
      emptyTitle: string;
      emptyBody: string;
      officialEventBadge: string;
      citizenProvidedBadge: string;
      loadOlderBtn: string;
      loadingMoreBtn: string;
    };
    evidence: {
      eyebrow: string;
      heading: string;
      subtitle: string;
      loadingTitle: string;
      loadingBody: string;
      unavailableTitle: string;
      errorTitle: string;
      emptyTitle: string;
      emptyBody: string;
      inspectBtn: string;
      inspectModalTitle: string;
      registeredReadOnlyBadge: string;
      evidenceIdLabel: string;
      mimeTypeLabel: string;
      uploadedAtLabel: string;
      citizenNoteLabel: string;
      readOnlyIntegrityNote: string;
      pdfMetadataOnlyNote: string;
      previewUnavailableNote: string;
      previewDecodeError: string;
      openAuthorizedFileBtn: string;
    };
    communication: {
      requestsEyebrow: string;
      requestsHeading: string;
      noInfoRequests: string;
      requestOpenBadge: string;
      requestAnsweredBadge: string;
      requestClosedBadge: string;
      officialSenderFallback: string;
      duePrefix: string;
      respondActionBtn: string;
      eyebrow: string;
      heading: string;
      loadingTitle: string;
      loadingBody: string;
      unavailableTitle: string;
      errorTitle: string;
      emptyTitle: string;
      emptyBody: string;
      senderCitizenBadge: string;
      senderDepartmentBadge: string;
      senderSystemBadge: string;
      loadMoreBtn: string;
      loadingMoreBtn: string;
      composerEyebrow: string;
      composerUnavailableBody: string;
      respondingToPrefix: string;
      clearTargetBtn: string;
      uncertainTitle: string;
      uncertainBody: string;
      reconcileBtn: string;
      dismissWarningBtn: string;
      composerLabel: string;
      composerPlaceholder: string;
      stagedFilesHeading: string;
      stagedNotRegisteredBadge: string;
      removeStagedAria: string;
      stagedNotePlaceholder: string;
      attachFileBtn: string;
      attachmentsNotAuthorizedNote: string;
      submittingBtn: string;
      submitBtn: string;
    };
    resolution: {
      sectionEyebrow: string;
      sectionHeading: string;
      sectionSubtitle: string;
      loadingTitle: string;
      loadingBody: string;
      unavailableTitle: string;
      unavailableBody: string;
      errorTitle: string;
      emptyTitle: string;
      emptyBody: string;
      staleNotice: string;
      malformedResponse: string;
      viewResolutionBtn: string;
      officialOutcomeEyebrow: string;
      defaultDecisionTitle: string;
      currentVersionBadge: string;
      historicalVersionBadge: string;
      versionPrefix: string;
      inspectingHistoricalNotice: string;
      returnCurrentDecisionBtn: string;
      decisionStatementLabel: string;
      issuingAuthorityLabel: string;
      authorityUndisclosed: string;
      issuedAtLabel: string;
      dateUndisclosed: string;
      decisionRefLabel: string;
      reasoningHeading: string;
      noReasoningProvided: string;
      policyRefsLabel: string;
      recordedActionsHeading: string;
      obligationsHeading: string;
      obligationPendingBadge: string;
      obligationCompletedBadge: string;
      obligationUnknownBadge: string;
      dueByPrefix: string;
      documentsHeading: string;
      documentsLoadingTitle: string;
      documentsLoadingBody: string;
      noDocumentsBody: string;
      viewDocumentBtn: string;
      downloadDocumentBtn: string;
      documentModalTitle: string;
      officialDocumentBadge: string;
      documentIdLabel: string;
      signatureMetaLabel: string;
      documentReadOnlyNote: string;
      decisionHistoryHeading: string;
      noHistoryBody: string;
      viewingDecisionBtn: string;
      inspectDecisionBtn: string;
      followUpRecordsHeading: string;
      appealRecordPrefix: string;
      reopeningRecordPrefix: string;
      feedbackRecordPrefix: string;
      noFeedbackHistoryBody: string;
      noAppealsBody: string;
      noReopeningsBody: string;
      feedbackUnavailableNote: string;
      appealUnavailableNote: string;
      reopeningUnavailableNote: string;
      nextStepsHeading: string;
      nextStepsSubtitle: string;
      historicalActionsDisabledNote: string;
      noAuthorizedNextStepsNote: string;
      continuedAssistanceNote: string;
      openHelpBtn: string;
      stepSupplementalInfo: string;
      stepAcknowledge: string;
      stepClarification: string;
      stepAppeal: string;
      stepReopening: string;
      stepFeedback: string;
      stepViewDocuments: string;
      stepViewFollowups: string;
      feedbackModalTitle: string;
      clarificationModalTitle: string;
      acknowledgementModalTitle: string;
      appealModalTitle: string;
      reopeningModalTitle: string;
      feedbackDisclosure: string;
      clarificationDisclosure: string;
      acknowledgementDisclosure: string;
      appealDisclosure: string;
      reopeningDisclosure: string;
      targetDecisionLabel: string;
      actionUnavailableNote: string;
      decisionConflictNotice: string;
      actionUncertainTitle: string;
      actionUncertainBody: string;
      reconcileActionBtn: string;
      appealTextLabel: string;
      reopeningTextLabel: string;
      clarificationTextLabel: string;
      acknowledgementNoteLabel: string;
      feedbackTextLabel: string;
      actionTextPlaceholder: string;
      stagedAttachmentsLabel: string;
      stagedLocalBadge: string;
      attachSupportingBtn: string;
      defaultConfirmationLabel: string;
      snapshotConfirmedNote: string;
      closeBtn: string;
      submittingActionBtn: string;
      submitActionBtn: string;
      actionAcknowledgedNote: string;
      dismissOutcomeBtn: string;
      leaveUnresolvedTitle: string;
      leaveUnresolvedBody: string;
      leaveUnresolvedConfirm: string;
      leaveUnresolvedCancel: string;
    };
  };
  notifications: {
    eyebrow: string;
    refreshBtn: string;
    refreshingBtn: string;
    preferencesBtn: string;
    loadingTitle: string;
    loadingBody: string;
    errorTitle: string;
    retryBtn: string;
    emptyTitle: string;
    emptyBody: string;
    staleNotice: string;
    filtersAriaLabel: string;
    filterAll: string;
    filterActionRequired: string;
    filterUnread: string;
    localFilterScopeNote: string;
    emptyFilterTitle: string;
    emptyFilterBody: string;
    clearFilterBtn: string;
    unreadBadge: string;
    readBadge: string;
    actionRequiredBadge: string;
    urgentBadge: string;
    deadlineLabel: string;
    inspectBtn: string;
    markReadBtn: string;
    markUnreadBtn: string;
    updatingReadBtn: string;
    readMutationUncertain: string;
    reconcileReadBtn: string;
    loadMoreBtn: string;
    loadingMoreBtn: string;
    supportingGuidance: string;
    detailModalTitle: string;
    timestampLabel: string;
    sourceAuthorityLabel: string;
    caseReferenceLabel: string;
    actionRequiredDisclosure: string;
    navPreferencesBtn: string;
    navHelpBtn: string;
    navCaseOverviewBtn: string;
    navCaseJourneyBtn: string;
    navCaseEvidenceBtn: string;
    navCaseCommunicationBtn: string;
    navCaseResolutionBtn: string;
    categories: {
      registration: string;
      case_development: string;
      departmental_communication: string;
      information_request: string;
      evidence_update: string;
      resolution_decision: string;
      decision_amendment: string;
      appeal_update: string;
      reopening_update: string;
      administrative: string;
      other: string;
    };
  };
  preferences: {
    sessionCheckingTitle: string;
    sessionCheckingBody: string;
    sessionUnavailableTitle: string;
    sessionUnavailableBody: string;
    sessionErrorTitle: string;
    authenticatedCitizenFallback: string;
    sessionIdPrefix: string;
    displayLanguageHeading: string;
    displayLanguageNote: string;
    legacyStorageHeading: string;
    legacyStorageDesc: string;
    clearLegacyBtn: string;
    legacyClearedNote: string;
    eyebrow: string;
    heading: string;
    subtitle: string;
    loadingTitle: string;
    loadingBody: string;
    errorTitle: string;
    retryBtn: string;
    unavailableTitle: string;
    unavailableBody: string;
    staleNotice: string;
    malformedResponse: string;
    channelsHeading: string;
    statusUnavailableBadge: string;
    channelInPortal: string;
    channelEmail: string;
    channelTelegram: string;
    channelWhatsApp: string;
    inPortalDesc: string;
    emailDesc: string;
    telegramDesc: string;
    whatsappDesc: string;
    removeChannelBtn: string;
    removeChannelConfirmTitle: string;
    removeChannelConfirmBody: string;
    categoriesHeading: string;
    mandatoryBadge: string;
    commLanguageHeading: string;
    commLanguageNote: string;
    consentHeading: string;
    grantConsentBtn: string;
    withdrawConsentBtn: string;
    unsavedChangesLabel: string;
    discardBtn: string;
    saveBtn: string;
    savingBtn: string;
    versionConflictNotice: string;
    reloadLatestBtn: string;
    saveUncertainBody: string;
    savedConfirmedNote: string;
  };
}

export const CITIZEN_COPY: Record<LanguageCode, CitizenPortalCopy> = {
  en: {
    shell: {
      portalLabel: 'Citizen Portal',
      workspaceSectionLabel: 'Workspace',
      newReport: 'New report',
      expandSidebar: 'Expand navigation sidebar',
      collapseSidebar: 'Collapse navigation sidebar',
      openMenu: 'Open navigation menu',
      closeMenu: 'Close navigation menu',
      homeNav: 'Home',
      grievancesNav: 'My grievances',
      updatesNav: 'Updates',
      updatesUnavailableAria: 'Updates (live count unavailable)',
      conversationsHeading: 'Conversations',
      conversationsUnavailable: 'No conversations yet.',
      helpNav: 'Help & support',
      accountNav: 'Account',
      signOutNav: 'Sign out',
      signingOutNav: 'Signing out...',
      workspaceTitles: {
        conversation: 'Report a grievance',
        grievances: 'My grievances',
        caseDetail: 'Registered grievance',
        updates: 'Updates',
        help: 'Help & support',
        profile: 'Account',
        notFound: 'Page not found',
      },
      reviewDraftButton: 'Review draft',
      draftActiveTag: 'Local draft active',
      selectLanguage: 'Select language',
      returnToLandingAria: 'CIPHER — Return to public landing page',
      searchConversationsAria: 'Search conversations',
      searchConversationsPlaceholder: 'Search conversations',
      clearSearchAria: 'Clear search',
      noMatchingConversations: 'No matching conversations.',
      searchLimitNote: 'Showing matches from the 50 most recent conversations.',
      newConversationFallback: 'New conversation',
      noSavedDrafts: 'No saved conversations yet.',
      deleteConversationAction: 'Delete conversation',
      conversationActionsAria: 'Conversation actions',
      updatesNewAria: 'Updates (new updates received)',
      backToGrievances: 'My grievances',
      dateGroups: {
        today: 'Today',
        yesterday: 'Yesterday',
        previous7Days: 'Previous 7 days',
        older: 'Older',
        undated: 'Earlier',
      },
      draftStatus: {
        saving: 'Saving',
        saved: 'Saved',
        unsaved: 'Offline — unsaved changes',
        paused: 'Paused',
        error: 'Your changes couldn’t be saved',
        checkingSubmission: 'Checking your submission',
      },
    },
    welcome: {
      eyebrow: 'A SPACE TO BE HEARD',
      headline: 'Every voice matters.',
      subtitle: 'Tell us what happened, in your own words.',
      offlineNotice: 'Online intake assistance is currently unavailable · Local draft only',
      offlineCompact: 'Local drafting available · Submission unavailable',
      howToReport: 'How to report',
      trackGrievance: 'Track a grievance',
      getAssistance: 'Get assistance',
      reassurance: 'You review your report before submitting it.',
      emergencyLabel: 'Emergency: Call 112',
    },
    composer: {
      inputLabel: 'Describe your concern in your own words',
      placeholder: 'Describe your concern in your own words...',
      localHint: 'Offline mode',
      connectedHint: 'Enter to send · Shift+Enter for new line',
      addAttachmentAria: 'Add attachments or voice recording',
      voiceAria: 'Record a voice statement',
      sendLocalAria: 'Add statement',
      sendOnlineAria: 'Send message to CIPHER',
      removeAttachmentAria: 'Remove attached file',
      localChipStatus: 'Added',
      modeOnlineLabel: 'Online',
      modeOfflineLabel: 'Offline',
      switchToOfflineAria: 'Online mode active. Click to switch to Offline mode',
      switchToOnlineAria: 'Offline mode active. Click to switch to Online mode',
      offlineModeUnavailableAria: 'Online mode active. Offline mode is currently unavailable',
      onlineModeUnavailableAria: 'Offline mode active. Online mode is currently unavailable',
    },
    conversation: {
      citizenBadgeLocal: 'Draft',
      citizenBadgeVoice: 'Voice statement',
      citizenStatementAria: 'Your statement',
      conversationLogAria: 'Grievance conversation',
      removedAttachmentLabel: 'Removed',
      msgSending: 'Sending…',
      msgAcknowledged: 'Received',
      msgProcessing: 'Processing',
      msgCompleted: 'Sent',
      msgFailed: 'Not sent',
      msgUncertain: 'Outcome uncertain',
      msgCancelled: 'Cancelled',
      linkedFilesLabel: 'Attached',
      offlineNoticeTitle: 'Online assistance is currently unavailable',
      offlineNoticeBody:
        'You can continue drafting your report, add files, or review your summary when you are ready.',
      openReviewAction: 'Review your report',
      scrollToLatest: 'Jump to latest',
      sessionNotice: '',
    },
    surfaces: {
      closeSurface: 'Close panel',
      addFilesAction: 'Add documents',
      addFilesDesc: 'PDF, Word, video, audio, or text (up to 50 MiB)',
      addImagesAction: 'Add photographs',
      addImagesDesc: 'JPG, PNG, WEBP, or GIF images from device',
      recordVoiceAction: 'Record your voice',
      recordVoiceDesc: 'Speak your statement and review the text',
      voiceEyebrow: 'VOICE STATEMENT',
      voiceTitle: 'Speak freely.',
      voiceRequesting: 'Requesting microphone access…',
      voicePaused: 'Recording paused',
      voiceFinalizing: 'Preparing recording…',
      voiceListenHeading: 'Listen to your statement.',
      voiceEditInvalidatedNote:
        'Editing the written statement requires re-confirming below before adding it to your conversation.',
      voiceUnavailableNote:
        'Audio stays on your device. Automatic transcription is currently unavailable.',
      evidenceEyebrow: 'SUPPORTING INFORMATION',
      evidenceTitle: 'Attachments',
      evidenceSubtitle: 'Add and manage files that support your report.',
      evidenceUnavailableNote:
        'Online file uploads are currently unavailable. Selected files remain attached to this draft.',
      reviewEyebrow: 'REVIEW',
      reviewTitle: 'Review your report',
      doneStaging: 'Done',
      processingModeHeading: 'Processing mode',
      onlineModeLabel: 'Online mode',
      onlineModeDesc: 'Standard cloud assistance',
      offlineModeLabel: 'Offline mode',
      offlineModeDesc: 'Private local assistance',
    },
    dialogs: {
      leaveTitle: 'Leave and discard unsaved changes?',
      leaveBody:
        'Leaving now may discard unsaved statements, files, or an active voice recording.',
      leaveConfirm: 'Discard & leave',
      leaveCancel: 'Stay here',
      newReportTitle: 'Start a new report?',
      newReportBody:
        'Starting a new report will clear your unsaved statements, attached files, and any unconfirmed voice recording.',
      newReportConfirm: 'Start new report',
      newReportCancel: 'Keep current draft',
      signOutTitle: 'Sign out?',
      signOutBody:
        'You have unsaved changes. Signing out may discard information that has not been saved.',
      signOutConfirm: 'Sign out',
      signOutCancel: 'Cancel',
      signOutError: 'Unable to sign out right now. Please try again.',
    },
    pages: {
      grievancesTitle: 'My grievances',
      grievancesSubtitle:
        'Track your submitted reports and view updates.',
      grievancesUnavailableTitle: 'Grievance history is currently unavailable',
      grievancesUnavailableBody:
        'We couldn’t load your grievances right now. Please try again shortly.',
      updatesTitle: 'Updates',
      updatesSubtitle:
        'Status updates and requests related to your reports.',
      updatesUnavailableTitle: 'Updates are currently unavailable',
      updatesUnavailableBody:
        'We couldn’t load your updates right now. Please try again shortly.',
      helpTitle: 'Here to help.',
      helpSubtitle:
        'Answers to common questions about reporting and tracking a grievance.',
      helpEmergencyTitle: 'Immediate Danger in India: Dial 112',
      helpEmergencyBody:
        'If an incident is currently unfolding, someone is injured, or you are in physical danger, contact India’s Emergency Response Support System (112) immediately rather than preparing an online report. CIPHER does not replace emergency dispatch.',
      helpDialLabel: 'Dial 112',
      helpFaqHeading: 'Frequently asked questions',
      helpFaqs: [
        {
          q: 'Do I need to know legal sections (BNS / IPC) to report a grievance?',
          a: 'No. Describe what happened in your own words by typing or recording audio. Your report is reviewed by an officer after submission.',
        },
        {
          q: 'Does CIPHER submit anything automatically?',
          a: 'No. You always review your report and give explicit confirmation before anything is officially submitted.',
        },
        {
          q: 'Is a CIPHER grievance registration automatically a statutory FIR?',
          a: 'No. Registering on CIPHER creates an official grievance record and does not automatically constitute a First Information Report (FIR).',
        },
        {
          q: 'Can I save a report and return to it later?',
          a: 'Yes. Saved conversations appear in your sidebar so you can resume them when signed in. If you are offline or have unsaved edits, we will warn you before leaving.',
        },
      ],
      accountTitle: 'Account & preferences',
      accountSubtitle:
        'Manage your profile details and display language.',
      notFoundTitle: 'Citizen Portal page not found',
      returnHome: 'Return to workspace',
    },
    review: {
      docEyebrow: 'CITIZEN DOCUMENT REVIEW',
      localDraftIdLabel: 'Local Draft ID',
      unavailableTitle: 'Official submission and backend review are currently unavailable',
      unavailableBody:
        'You can review your citizen-entered information and export a personal unregistered draft summary. Official grievance registration requires a verified backend service.',
      submissionPreventedTitle: 'Submission prevented — registration service unavailable',
      submissionUncertainTitle: 'Submission outcome uncertain',
      registrationFailedTitle: 'Registration failed',
      correlationIdLabel: 'Reference',
      section1Eyebrow: '01 · YOUR GRIEVANCE',
      section1Title: 'Incident description',
      editSummary: 'Edit Summary',
      incidentDescriptionLabel: 'Incident description',
      cancel: 'Cancel',
      saveSummary: 'Save Summary',
      noDescriptionYet: 'No description entered yet.',
      section2Eyebrow: '02 · YOUR ORIGINAL STATEMENTS',
      section2Title: 'Citizen Source Statements',
      markStatementsReviewed: 'Mark Statements Reviewed',
      unreviewedNoticeSingular: '1 additional citizen statement was added separately from the summary above.',
      unreviewedNoticePlural: 'additional citizen statements were added separately from the summary above.',
      noStatementsYet: 'No chronological statements recorded yet.',
      statementPrefix: 'Statement',
      reviewedVoiceTag: 'Reviewed Voice',
      appendAction: 'Append',
      includedReviewedBadge: 'Included in summary',
      additionalBadge: 'Additional',
      section3Eyebrow: '03 · SUPPORTING INFORMATION',
      section3Title: 'Attachments',
      manageFiles: 'Manage Files',
      noFilesSelected: 'No files selected.',
      localOnlyBadge: 'Local Only',
      section4Eyebrow: '04 · REVIEW AND CONFIRMATION',
      smsUpdates: 'SMS updates',
      whatsappUpdates: 'WhatsApp updates',
      emailUpdates: 'Email updates',
      classificationLabel: 'Classification & Routing:',
      classificationUnavailable: 'Unavailable until backend review is connected.',
      firNotice:
        'Submitting a CIPHER grievance does not automatically constitute a statutory First Information Report (FIR).',
      confirmCheckboxDesc:
        'Explicit citizen confirmation is required before registration can be attempted.',
      confirmValidationHint: 'Please review and check the confirmation box above first.',
      confirmationInvalidatedNotice:
        'Your grievance details or files changed after your previous confirmation. Please review and confirm again.',
      exportLocalDraft: 'Export Local Draft (.txt)',
      exportedLocalDraft: 'Exported (.txt)',
      discardDraft: 'Discard Draft',
      submissionUnavailableBtn: 'Submission unavailable',
      registeredBadge: 'Registered',
      statusLabel: 'Status',
      departmentLabel: 'Department',
      pendingAssignment: 'Pending assignment',
      closeBtn: 'Close',
      discardDialogTitle: 'Discard this unsaved draft?',
      discardDialogBody:
        'Your draft is held only in this tab’s memory. Discarding will permanently remove your statements, local files, and any active voice recording.',
      discardDialogConfirm: 'Discard Draft',
      discardDialogCancel: 'Keep Draft',
      formalReviewEyebrow: 'FORMAL REVIEW',
      formalReviewTitle: 'Review your grievance',
      formalReviewSubtitle:
        'Check that your report reflects what you want to communicate before confirming it.',
      statusReviewedLocally: 'Reviewed locally',
      statusChangesRequireReview: 'Changes require review',
      statusLocalDraft: 'Local draft',
      statusRegistrationUnavailable: 'Official submission unavailable',
      section4ContactEyebrow: '04 · CONTACT AND SUBMISSION PREFERENCES',
      section4ContactTitle: 'Optional citizen notification channels',
      contactChannelUnverifiedNote:
        'Channel delivery remains unverified until backend contact verification is connected.',
      contactNoneSelected: 'No update channels selected in this draft.',
      section5Eyebrow: '05 · REVIEW REQUIREMENTS AND DISCLOSURES',
      section5Title: 'Local readiness & system boundaries',
      reqLocalHeading: 'Local prerequisites',
      reqBackendHeading: 'Backend-dependent prerequisites (unavailable)',
      reqInfoHeading: 'Informational notices',
      reqMissingNarrative: 'Write or include a grievance narrative before confirmation.',
      reqBackendUnavailable:
        'You can review your report locally. Official registration and automated validation are currently unavailable.',
      reqTabMemoryDisclosure:
        'Please save or finish submitting your report before closing this page.',
      reqLocalReviewNotSubmission:
        'Local review confirmation records your intent inside this draft and does not register a grievance.',
      section6Eyebrow: '06 · EXPLICIT CITIZEN CONFIRMATION',
      section6Title: 'Confirm report accuracy',
      confirmationCheckboxLabel:
        'I have reviewed the information in this report and confirm that it reflects what I intend to submit.',
      reviewedLocallyStatus: 'Reviewed locally (Revision',
      confirmLocalReviewHint: 'Local review confirmed. Official submission remains unavailable.',
      viewInConversationAction: 'View in conversation',
      localFileNotUploaded: 'Local file — not uploaded',
      narrativeConflictNotice:
        'The underlying grievance summary changed while you were editing. Choose how to proceed:',
      narrativeConflictKeep: 'Keep my edits',
      narrativeConflictLoadLatest: 'Load latest',
      submittingTitle: 'Submitting your grievance',
      submittingBody: 'Please wait while the registration request is being processed.',
      uncertainTitle: 'Registration status could not be confirmed.',
      uncertainBody:
        'Your request may have been received. Submitting it again before checking its status could create a duplicate grievance.',
      reconcilingTitle: 'Checking registration status',
      reconciliationUnavailableNote:
        'Authoritative status reconciliation is currently unavailable.',
      reconcileAction: 'Check registration status',
      receiptEyebrow: 'REGISTRATION RECEIPT',
      receiptHeading: 'Your grievance has been registered',
      receiptSubtitle:
        'Keep your grievance reference for future communication and status updates.',
      referenceLabel: 'Official Grievance Reference',
      copyRefBtn: 'Copy reference',
      copiedRefBtn: 'Copied',
      copyRefFailed: 'Unable to access clipboard. Please copy the reference manually.',
      registeredAtLabel: 'Registered At',
      startNewReportBtn: 'Start a new report',
      receiptNonFirNote:
        'Registration creates an official CIPHER grievance intake record. It is not automatically a statutory FIR or legal determination.',
      receiptSealNote:
        'This institutional mark acknowledges a confirmed system registration record.',
      viewGrievanceBtn: 'View grievance',
      viewGrievanceUnavailableNote:
        'Live case workspace retrieval is currently unavailable. Your official reference remains preserved above.',
    },
    evidence: {
      replaceFileAria: 'Replace supporting file',
      dismiss: 'Dismiss',
      selectFilesAria: 'Select supporting files',
      selectImagesPrompt: 'Select images from your device (JPG, PNG, WEBP, GIF)',
      selectAllFilesPrompt: 'Select files from your device for local staging',
      limitAndRejectedHint: 'Up to 50 MiB per file · SVG & executables rejected',
      chooseFiles: 'Choose Files',
      locallySelectedHeading: 'Locally Selected Files',
      selectedLocallyMeta: 'Selected locally (not uploaded)',
      localOnlyBadge: 'Local Only',
      linkedToStatementBadge: 'Linked to statement',
      replaceFileTitle: 'Replace file',
      removeFileTitle: 'Remove file',
      fileDescAriaPrefix: 'Description for',
      fileDescPlaceholder: 'Optional note about this file...',
      emptyTitle: 'Supporting evidence',
      emptyBody: 'You can add files that help explain your grievance.',
      metadataDateAdded: 'Added to draft',
      metadataLastModified: 'Browser-reported file modified',
      metadataTypeLabel: 'Reported type',
      metadataSizeLabel: 'Byte size',
      localOnlyStatus: 'Available in local draft · Not uploaded',
      checksumLabel: 'Local SHA-256 checksum',
      checksumComputeBtn: 'Calculate local SHA-256',
      checksumComputing: 'Calculating…',
      checksumTooLarge: 'Local SHA-256 inspection is limited to files up to 25 MiB to protect memory.',
      checksumUnsupported: 'Web Crypto SHA-256 is unavailable in this browser context.',
      checksumNote:
        'A checksum identifies these file bytes. It does not verify the authenticity or origin of the evidence.',
      descLabel: 'How does this evidence relate to your grievance?',
      descEditBtn: 'Edit note',
      descSaveBtn: 'Save',
      descCancelBtn: 'Cancel',
      descEmpty: 'No citizen description added yet.',
      assocHeading: 'Related citizen statements & grievance',
      assocGrievanceLabel: 'Include as grievance-level supporting evidence',
      assocStatementsEmpty: 'Accept a conversation statement first to link this file to a specific turn.',
      assocStatementPrefix: 'Statement',
      replacementHistoryHeading: 'Local replacement history',
      replacementHistoryNote: 'Records local file replacements made inside this unsaved draft.',
      replacedFromPrefix: 'Replaced',
      removeConfirmTitle: 'Remove this evidence file from your local draft?',
      removeConfirmBody:
        'This removes the file and its local associations from your current draft. Previous review confirmation will need to be re-checked.',
      removeConfirmBtn: 'Remove from draft',
      removeCancelBtn: 'Keep file',
      inspectAriaPrefix: 'Inspect',
      zoomInAria: 'Zoom in image',
      zoomOutAria: 'Zoom out image',
      zoomResetAria: 'Reset image zoom',
      fitViewLabel: 'Fit',
      previewUnavailable: 'An inline preview is not available for this file type.',
      previewDecodeError: 'This file could not be previewed locally. File metadata remains intact.',
      textPreviewTruncated: 'Showing first 32 KiB of plain text.',
      loadingTextPreview: 'Loading plain-text preview…',
    },
    voice: {
      languageLabel: 'Language',
      voiceLangGroupAria: 'Voice reporting language',
      startRecordingAria: 'Start voice recording',
      stopRecordingAria: 'Stop voice recording',
      resumeRecordingAria: 'Resume voice recording',
      startRecordingBtn: 'Start Recording',
      pauseBtn: 'Pause',
      resumeBtn: 'Resume',
      stopAndReviewBtn: 'Stop & Review',
      discardBtn: 'Discard',
      browserSpeechOptInLabel: 'Optional browser speech-to-text assist',
      browserSpeechOptInDesc:
        'Uses your browser SpeechRecognition API (audio may be processed by your browser vendor, not CIPHER).',
      recordedAudioHeading: 'Recorded Audio Playback',
      noPlayableAudio: 'No playable audio recording is available for this attempt.',
      writtenStatementLabel: 'Written Statement (Review or type what you spoke)',
      originBrowserSpeech: 'Browser Speech Transcript (Unconfirmed)',
      originCitizenCorrected: 'Citizen-Edited Transcript (Unconfirmed)',
      originManual: 'Citizen-Entered (Unconfirmed)',
      originNotConfirmed: 'Not Yet Confirmed',
      transcriptPlaceholder:
        'If automatic speech assist was not used or produced no text, type your statement here...',
      confirmedOnlyNote:
        'Only confirmed text you review below is added to your local conversation draft.',
      existingDescriptionLegend: 'Your draft already contains an incident description',
      applyStatementOnly: 'Add as separate citizen statement',
      applyAppendBelow: 'Append below existing description',
      confirmCheckboxLabel:
        'I have reviewed this written statement and confirm it accurately reflects what I want to add to my draft.',
      voiceInputLabel: 'Voice Input',
      statusListening: 'Listening',
      statusProcessing: 'Transcribing…',
      statusCompleted: 'Transcription ready',
      instructionListening: 'Speak naturally in your preferred language.',
      instructionPaused: 'Recording paused. Resume when you are ready.',
      instructionProcessing: 'Converting your speech into an editable statement.',
      instructionError: 'Check microphone access or try again.',
      discardConfirmTitle: 'Discard voice recording?',
      discardConfirmBody: 'Your current recording will be cleared and cannot be recovered.',
      discardConfirmAction: 'Discard recording',
    },
    document: {
      accessButtonLabel: 'Document',
      accessButtonAriaOpen: 'Close Living Document',
      accessButtonAriaClosed: 'Open Living Document',
      unseenUpdateLabel: 'Document updated',
      eyebrow: 'LIVING DOCUMENT',
      title: 'Your grievance',
      notSubmittedNote: 'Not yet submitted',
      closePanelAria: 'Close Living Document panel',
      statusLocalDraft: 'Draft',
      statusChangesRequireReview: 'Needs review',
      statusReviewedLocally: 'Reviewed',
      sec1Eyebrow: '01 — INCIDENT',
      sec1Title: 'Incident description',
      narrativeProvenanceEdited: 'Edited by you',
      narrativeProvenanceFromStatements: 'Based on your statement',
      narrativeEmpty: 'No incident description added yet.',
      editBtn: 'Edit',
      saveBtn: 'Save',
      cancelBtn: 'Cancel',
      narrativeInputLabel: 'Incident description',
      conflictNotice:
        'The summary changed while you were editing. Choose how to proceed:',
      conflictKeepMine: 'Keep my edits',
      conflictLoadLatest: 'Load latest',
      sec2Eyebrow: '02 — STATEMENTS',
      sec2Title: 'Your statements',
      statementsEmpty: 'Your statements will appear here.',
      modalityWritten: 'Written',
      modalityVoice: 'Voice',
      showMore: 'Read full text',
      showLess: 'Show less',
      viewInConversation: 'View in conversation',
      appendToNarrative: 'Include in description',
      incorporatedBadge: 'Included',
      unreviewedBadge: 'Needs review',
      removedFilesPrefix: 'Removed:',
      sec3Eyebrow: '03 — ATTACHMENTS',
      sec3Title: 'Attachments',
      evidenceEmpty: 'No attachments added yet.',
      manageEvidenceBtn: 'Manage files',
      linkedToStatementPrefix: 'Attached to statement',
      unassignedEvidence: 'Not linked to a statement yet',
      replacedPreviousPrefix: 'Replaced:',
      localOnlyStatus: 'Not yet uploaded',
      sec4Eyebrow: '04 — CHECKLIST',
      sec4Title: 'Review checklist',
      reqMissingNarrative: 'Add or write a grievance narrative before submission review.',
      reqUnreviewedSingular: '1 additional citizen statement requires your review.',
      reqUnreviewedPlural: 'additional citizen statements require your review.',
      reqConfirmationInvalidated: 'Document changed after confirmation — re-confirmation required.',
      reqConfirmationNeeded: 'Explicit citizen review confirmation is required before registration.',
      reqConfirmedLocally: 'Locally reviewed and confirmed for your current revision.',
      reqSubmissionUnavailable:
        'Official submission and automated analysis are unavailable (backend not connected).',
      contactPrefsHeading: 'Update preferences in draft',
      openReviewBtn: 'Review & confirm',
      exportDraftBtn: 'Export draft (.txt)',
      exportedDraftBtn: 'Exported (.txt)',
      announceAvailable: 'Your Living Document is now available.',
      announceStatementAdded: 'New citizen statement added to your Living Document.',
      announceNarrativeUpdated: 'Grievance narrative updated in your Living Document.',
      announceEvidenceUpdated: 'Supporting evidence updated in your Living Document.',
      announceReviewUpdated: 'Document review status updated.',
      overlayDialogTitle: 'Living Document — Your grievance',
      returnToConversation: 'Return to conversation',
    },
    cases: {
      states: {
        unauthenticatedTitle: 'Authentication required',
        forbiddenTitle: 'Access denied',
      },
      library: {
        eyebrow: 'GRIEVANCE LIBRARY',
        loadingTitle: 'Checking grievance records',
        loadingBody: 'Requesting authorized grievance history from CIPHER.',
        errorTitle: 'Unable to retrieve grievances',
        queryErrorBody: 'Unable to query grievance records.',
        malformedResponse: 'Received an unexpected grievance list format from the service.',
        emptyTitle: 'No grievances found',
        emptyBody: 'No registered grievances were found for your session.',
        staleNotice: 'Showing previously loaded records; the latest refresh did not complete.',
        searchPlaceholder: 'Filter loaded grievances by reference, status, or summary',
        sortLabel: 'Order',
        sortNewest: 'Newest',
        sortOldest: 'Oldest',
        localFilterScopeNote:
          'Search and sort apply to grievances currently loaded in this view.',
        noFilterMatchesTitle: 'No matching grievances in loaded list',
        noFilterMatchesBody: 'Clear or adjust your filter text to view loaded grievances.',
        clearSearchBtn: 'Clear filter',
        openCaseAction: 'Open case',
        loadMoreBtn: 'Load older grievances',
        loadingMoreBtn: 'Loading…',
        localDraftBadge: 'Unregistered Local Draft (In Memory Only)',
        inspectDraftBtn: 'Inspect Draft',
        localDraftNote:
          'This local draft has not been registered as an official grievance. Attached local files:',
      },
      workspace: {
        eyebrow: 'YOUR CASE',
        backToLibrary: 'Back to My grievances',
        refreshBtn: 'Refresh',
        refreshingBtn: 'Refreshing…',
        retryBtn: 'Retry',
        untitledHeading: 'Registered Grievance Record',
        copyBtn: 'Copy reference',
        copiedBtn: 'Copied',
        copyFailedNote: 'Unable to access clipboard. Please copy the reference manually.',
        registeredAtLabel: 'Registered At',
        departmentLabel: 'Department',
        departmentUndisclosed: 'Not yet disclosed',
        categoryLabel: 'Category',
        categoryUndisclosed: 'Not specified',
        locationLabel: 'Location',
        loadingTitle: 'Loading grievance record',
        loadingBody: 'Retrieving authoritative case details and lifecycle state.',
        unavailableTitle: 'Case workspace is currently unavailable',
        errorTitle: 'Unable to load this grievance',
        caseNotFoundTitle: 'Grievance record not found',
        caseNotFoundBody:
          'No authorized grievance matching this reference was returned for your account.',
        malformedResponse: 'The case record received from the service was incomplete or invalid.',
        staleNotice: 'Displaying previously loaded case information while refresh failed.',
        invalidReferenceTitle: 'Invalid grievance reference',
        invalidReferenceBody:
          'This URL does not contain a valid official grievance reference identifier.',
        localDraftRouteTitle: 'Local drafts do not have a case workspace',
        localDraftRouteBody:
          'This identifier belongs to an unregistered local browser draft. Only officially registered grievances open in the case workspace.',
        sectionTabsAria: 'Case sections',
        tabOverview: 'Overview',
        tabJourney: 'Journey',
        tabEvidence: 'Evidence',
        tabCommunication: 'Communication',
        tabResolution: 'Resolution',
        narrativeEyebrow: 'REGISTERED RECORD',
        narrativeHeading: 'Registered grievance narrative',
        readOnlyRecordBadge: 'Authoritative read-only record',
        nonFirDisclosure:
          'An official CIPHER grievance registration record does not automatically constitute a statutory FIR or legal determination.',
        evidenceCountSuffix: 'registered evidence item(s) associated with this case.',
        seeEvidenceTabNote: 'View registered evidence status and metadata.',
        openEvidenceTabBtn: 'View evidence',
        commsCountSuffix: 'official or citizen communication entry(ies) recorded.',
        seeCommsTabNote: 'View case messages and departmental information requests.',
        openCommsTabBtn: 'View communication',
        lazyLoading: 'Loading case workspace…',
      },
      journey: {
        eyebrow: 'THE GOLDEN JOURNEY',
        heading: 'Case lifecycle',
        subtitle: 'Genuine case events recorded by CIPHER in authoritative sequence.',
        loadingTitle: 'Loading case journey',
        loadingBody: 'Requesting confirmed lifecycle events.',
        unavailableTitle: 'Case journey unavailable',
        errorTitle: 'Unable to load case journey',
        emptyTitle: 'No lifecycle events recorded yet',
        emptyBody: 'Confirmed events will appear here as the case progresses.',
        officialEventBadge: 'Official event',
        citizenProvidedBadge: 'Citizen update',
        loadOlderBtn: 'Load earlier events',
        loadingMoreBtn: 'Loading…',
      },
      evidence: {
        eyebrow: 'REGISTERED EVIDENCE',
        heading: 'Associated case files',
        subtitle: 'Read-only evidence records registered with this grievance.',
        loadingTitle: 'Loading registered evidence',
        loadingBody: 'Requesting registered evidence metadata.',
        unavailableTitle: 'Registered evidence unavailable',
        errorTitle: 'Unable to load registered evidence',
        emptyTitle: 'No registered evidence attached',
        emptyBody: 'No files are currently registered with this grievance record.',
        inspectBtn: 'Inspect',
        inspectModalTitle: 'Registered Evidence Inspection',
        registeredReadOnlyBadge: 'Registered record (Read-only)',
        evidenceIdLabel: 'Server Evidence ID',
        mimeTypeLabel: 'Reported type & size',
        uploadedAtLabel: 'Recorded at',
        citizenNoteLabel: 'Citizen note',
        readOnlyIntegrityNote:
          'Registered evidence cannot be silently overwritten or removed from the browser.',
        pdfMetadataOnlyNote:
          'PDF documents are displayed as metadata records here for browser isolation safety.',
        previewUnavailableNote:
          'No authorized inline preview URL was provided for this registered item.',
        previewDecodeError: 'This media item could not be decoded in the browser preview.',
        openAuthorizedFileBtn: 'Open authorized file',
      },
      communication: {
        requestsEyebrow: 'ACTION REQUIRED',
        requestsHeading: 'Information requests',
        noInfoRequests: 'No pending departmental information requests.',
        requestOpenBadge: 'Open request',
        requestAnsweredBadge: 'Responded',
        requestClosedBadge: 'Closed',
        officialSenderFallback: 'Departmental unit',
        duePrefix: 'Due:',
        respondActionBtn: 'Respond to request',
        eyebrow: 'CASE CORRESPONDENCE',
        heading: 'Communication log',
        loadingTitle: 'Loading case communications',
        loadingBody: 'Requesting citizen and departmental correspondence.',
        unavailableTitle: 'Case communications unavailable',
        errorTitle: 'Unable to load communications',
        emptyTitle: 'No correspondence recorded yet',
        emptyBody: 'Official departmental messages and citizen responses will appear here.',
        senderCitizenBadge: 'Citizen',
        senderDepartmentBadge: 'Departmental Desk',
        senderSystemBadge: 'Official Notice',
        loadMoreBtn: 'Load more correspondence',
        loadingMoreBtn: 'Loading…',
        composerEyebrow: 'SUPPLEMENTAL RESPONSE',
        composerUnavailableBody:
          'Sending supplemental case responses is currently unavailable or not permitted for this case state.',
        respondingToPrefix: 'Responding to:',
        clearTargetBtn: 'Clear target',
        uncertainTitle: 'Response transmission outcome uncertain',
        uncertainBody:
          'Do not submit again immediately. Check whether the server received your previous response.',
        reconcileBtn: 'Check submission status',
        dismissWarningBtn: 'Dismiss',
        composerLabel: 'Additional clarification or response',
        composerPlaceholder: 'Provide plain-text clarification requested for this grievance...',
        stagedFilesHeading: 'Locally staged supplemental files (not yet sent)',
        stagedNotRegisteredBadge: 'Staged locally',
        removeStagedAria: 'Remove staged supplemental file',
        stagedNotePlaceholder: 'Optional note about this file',
        attachFileBtn: 'Attach supplemental file',
        attachmentsNotAuthorizedNote:
          'File attachments are enabled only when requested or authorized by the case desk.',
        submittingBtn: 'Sending response…',
        submitBtn: 'Send response',
      },
      resolution: {
        sectionEyebrow: 'OFFICIAL OUTCOME',
        sectionHeading: 'Resolution',
        sectionSubtitle:
          'View the official outcome of your grievance and any available next steps.',
        loadingTitle: 'Loading resolution record',
        loadingBody: 'Retrieving official resolution details and authorized actions.',
        unavailableTitle: 'Official resolution information is currently unavailable',
        unavailableBody:
          'Resolution details and available follow-up actions will appear here when the authorized case service is connected.',
        errorTitle: 'Unable to load resolution details',
        emptyTitle: 'No resolution record available yet',
        emptyBody: 'No official resolution decision has been recorded for this grievance yet.',
        staleNotice:
          'Showing previously loaded resolution details; the latest refresh could not be completed.',
        malformedResponse:
          'The resolution payload received from the service was incomplete or invalid.',
        viewResolutionBtn: 'View resolution',
        officialOutcomeEyebrow: 'OFFICIAL OUTCOME',
        defaultDecisionTitle: 'Official decision',
        currentVersionBadge: 'Current decision',
        historicalVersionBadge: 'Historical decision',
        versionPrefix: 'Version',
        inspectingHistoricalNotice:
          'You are viewing a historical decision version. Current follow-up actions apply only to the current decision.',
        returnCurrentDecisionBtn: 'View current decision',
        decisionStatementLabel: 'Official decision statement',
        issuingAuthorityLabel: 'Issuing authority',
        authorityUndisclosed: 'Not disclosed',
        issuedAtLabel: 'Issued at',
        dateUndisclosed: 'Not specified',
        decisionRefLabel: 'Decision reference',
        reasoningHeading: 'Reasoning behind the decision',
        noReasoningProvided: 'No additional reasoning has been provided in the available record.',
        policyRefsLabel: 'Referenced policies',
        recordedActionsHeading: 'Recorded actions',
        obligationsHeading: 'Outstanding citizen obligations',
        obligationPendingBadge: 'Action required',
        obligationCompletedBadge: 'Completed',
        obligationUnknownBadge: 'Status undisclosed',
        dueByPrefix: 'Due by',
        documentsHeading: 'Official documents',
        documentsLoadingTitle: 'Loading official documents',
        documentsLoadingBody: 'Checking authorized resolution documents.',
        noDocumentsBody: 'No official documents are attached to this resolution record.',
        viewDocumentBtn: 'Inspect',
        downloadDocumentBtn: 'Open authorized file',
        documentModalTitle: 'Official Resolution Document',
        officialDocumentBadge: 'Official document (Read-only)',
        documentIdLabel: 'Document ID',
        signatureMetaLabel: 'Signature metadata',
        documentReadOnlyNote:
          'Official documents are read-only records issued by the handling authority.',
        decisionHistoryHeading: 'Decision history',
        noHistoryBody: 'No prior decision versions are recorded.',
        viewingDecisionBtn: 'Viewing',
        inspectDecisionBtn: 'Inspect version',
        followUpRecordsHeading: 'Recorded follow-up actions',
        appealRecordPrefix: 'Appeal',
        reopeningRecordPrefix: 'Reopening request',
        feedbackRecordPrefix: 'Citizen feedback',
        noFeedbackHistoryBody: 'No citizen feedback has been recorded for this decision.',
        noAppealsBody: 'No appeals have been recorded for this grievance.',
        noReopeningsBody: 'No reopening requests have been recorded for this grievance.',
        feedbackUnavailableNote: 'Feedback retrieval is currently unavailable.',
        appealUnavailableNote: 'Appeal history is currently unavailable.',
        reopeningUnavailableNote: 'Reopening history is currently unavailable.',
        nextStepsHeading: 'Your next steps',
        nextStepsSubtitle:
          'Actions shown below reflect only operations currently permitted for this record.',
        historicalActionsDisabledNote:
          'Return to the current decision version to see available follow-up actions.',
        noAuthorizedNextStepsNote:
          'No additional follow-up actions are currently authorized in this view.',
        continuedAssistanceNote:
          'General guidance and safety information remain available independently.',
        openHelpBtn: 'Help & support',
        stepSupplementalInfo: 'Provide additional information',
        stepAcknowledge: 'Acknowledge receipt',
        stepClarification: 'Request clarification',
        stepAppeal: 'Submit an appeal',
        stepReopening: 'Request reopening',
        stepFeedback: 'Provide feedback',
        stepViewDocuments: 'View official documents',
        stepViewFollowups: 'View follow-up record',
        feedbackModalTitle: 'Provide feedback on this resolution',
        clarificationModalTitle: 'Request clarification',
        acknowledgementModalTitle: 'Acknowledge receipt of official decision',
        appealModalTitle: 'Submit an appeal',
        reopeningModalTitle: 'Request case reopening',
        feedbackDisclosure:
          'Providing feedback shares your experience and does not by itself accept the decision, waive rights, or submit an appeal.',
        clarificationDisclosure:
          'A clarification request asks the handling unit to explain this decision and does not constitute an appeal or reopen the case.',
        acknowledgementDisclosure:
          'Acknowledging receipt records only that you have received notice of this decision; it does not waive review or appeal rights.',
        appealDisclosure:
          'Submitting an appeal is a formal review request governed by authoritative policy rules and does not guarantee modification of the decision.',
        reopeningDisclosure:
          'Submitting a reopening request asks the authority to reconsider the case; it does not automatically reopen the grievance.',
        targetDecisionLabel: 'Target decision',
        actionUnavailableNote:
          'This follow-up action is currently unavailable or not permitted for this decision.',
        decisionConflictNotice:
          'The official decision updated while you were preparing this action. Please review the current decision and re-confirm before submitting.',
        actionUncertainTitle: 'Submission outcome could not be confirmed',
        actionUncertainBody:
          'Your request may have reached the server. Check status rather than submitting a duplicate.',
        reconcileActionBtn: 'Check status',
        appealTextLabel: 'Citizen-authored appeal grounds',
        reopeningTextLabel: 'Citizen-authored reopening reason',
        clarificationTextLabel: 'Question or clarification needed',
        acknowledgementNoteLabel: 'Optional acknowledgement note',
        feedbackTextLabel: 'Your feedback (optional details)',
        actionTextPlaceholder: 'Write clearly in plain text...',
        stagedAttachmentsLabel: 'Locally staged supporting files (not uploaded)',
        stagedLocalBadge: 'Staged in memory',
        attachSupportingBtn: 'Attach supporting file',
        defaultConfirmationLabel:
          'I have reviewed my statement and confirm I wish to submit this follow-up request.',
        snapshotConfirmedNote: 'Confirmation snapshot locked in memory',
        closeBtn: 'Close',
        submittingActionBtn: 'Submitting…',
        submitActionBtn: 'Submit',
        actionAcknowledgedNote: 'Your follow-up action has been acknowledged.',
        dismissOutcomeBtn: 'Dismiss',
        leaveUnresolvedTitle: 'Leave case with an unsent draft or unresolved action?',
        leaveUnresolvedBody:
          'You have an unsent follow-up draft or unresolved submission check in tab memory. Leaving this case workspace will clear it.',
        leaveUnresolvedConfirm: 'Leave case',
        leaveUnresolvedCancel: 'Stay on case',
      },
    },
    notifications: {
      eyebrow: 'STAY INFORMED',
      refreshBtn: 'Refresh',
      refreshingBtn: 'Refreshing…',
      preferencesBtn: 'Preferences',
      loadingTitle: 'Checking updates',
      loadingBody: 'Requesting authorized notifications from CIPHER.',
      errorTitle: 'Unable to retrieve updates',
      retryBtn: 'Retry',
      emptyTitle: 'You’re up to date.',
      emptyBody: 'No updates were returned for your current authorized scope.',
      staleNotice: 'Showing previously loaded updates; the latest refresh failed.',
      filtersAriaLabel: 'Filter updates',
      filterAll: 'All updates',
      filterActionRequired: 'Action required',
      filterUnread: 'Unread',
      localFilterScopeNote:
        'Filters apply only to updates currently loaded in this view.',
      emptyFilterTitle: 'No matching updates in loaded list',
      emptyFilterBody:
        'No updates in the loaded records matched this filter.',
      clearFilterBtn: 'Show all updates',
      unreadBadge: 'Unread',
      readBadge: 'Read',
      actionRequiredBadge: 'Action required',
      urgentBadge: 'Urgent',
      deadlineLabel: 'Deadline',
      inspectBtn: 'Inspect',
      markReadBtn: 'Mark as read',
      markUnreadBtn: 'Mark unread',
      updatingReadBtn: 'Updating…',
      readMutationUncertain:
        'Unable to confirm whether read status changed on the server.',
      reconcileReadBtn: 'Check status',
      loadMoreBtn: 'Load more',
      loadingMoreBtn: 'Loading…',
      supportingGuidance:
        'Updates announce developments across your registered grievances. Reading a notification does not replace opening the authoritative grievance record or submitting formal responses.',
      detailModalTitle: 'Notification Details',
      timestampLabel: 'Recorded at',
      sourceAuthorityLabel: 'Source',
      caseReferenceLabel: 'Grievance reference',
      actionRequiredDisclosure:
        'This notice indicates an action is required in the grievance workspace.',
      navPreferencesBtn: 'Open preferences',
      navHelpBtn: 'Help & support',
      navCaseOverviewBtn: 'Open case',
      navCaseJourneyBtn: 'View journey',
      navCaseEvidenceBtn: 'View evidence',
      navCaseCommunicationBtn: 'Open correspondence',
      navCaseResolutionBtn: 'View resolution',
      categories: {
        registration: 'Registration',
        case_development: 'Case development',
        departmental_communication: 'Departmental communication',
        information_request: 'Information request',
        evidence_update: 'Evidence update',
        resolution_decision: 'Resolution decision',
        decision_amendment: 'Decision amendment',
        appeal_update: 'Appeal update',
        reopening_update: 'Reopening update',
        administrative: 'Administrative notice',
        other: 'Update',
      },
    },
    preferences: {
      sessionCheckingTitle: 'Checking session status',
      sessionCheckingBody:
        'Verifying citizen authentication and profile availability.',
      sessionUnavailableTitle: 'Session and profile information unavailable',
      sessionUnavailableBody:
        'Authentication and citizen profile services are not connected in this build. No fabricated identity or account details are displayed.',
      sessionErrorTitle: 'Unable to verify session',
      authenticatedCitizenFallback: 'Authenticated Citizen',
      sessionIdPrefix: 'Session ID',
      displayLanguageHeading: 'Display Language Preference',
      displayLanguageNote:
        'Interface labels adapt immediately across English, Hindi, and Marathi without modifying your citizen-authored statements.',
      legacyStorageHeading: 'Legacy Prototype Browser Storage',
      legacyStorageDesc:
        'Earlier prototype browser data (cipher_portal_state_v1) exists on this device. It is ignored by the current portal and can be cleared.',
      clearLegacyBtn: 'Clear Legacy Citizen Data',
      legacyClearedNote:
        'Legacy citizen prototype browser data (cipher_portal_state_v1) has been cleared.',
      eyebrow: 'COMMUNICATION CONTROL',
      heading: 'Communication preferences',
      subtitle: 'Choose how CIPHER keeps you informed, where supported.',
      loadingTitle: 'Loading communication preferences',
      loadingBody:
        'Checking authorized channels, notification categories, and consent settings.',
      errorTitle: 'Unable to load preferences',
      retryBtn: 'Retry',
      unavailableTitle: 'Communication preferences are currently unavailable',
      unavailableBody:
        'Preference, channel verification, and consent settings are disabled while the backend preference service is not connected.',
      staleNotice: 'Displaying previously loaded preferences.',
      malformedResponse:
        'Received an unrecognized preference payload from the service.',
      channelsHeading: 'Communication channels',
      statusUnavailableBadge: 'Unavailable',
      channelInPortal: 'In-portal updates',
      channelEmail: 'Email notifications',
      channelTelegram: 'Telegram updates',
      channelWhatsApp: 'WhatsApp updates',
      inPortalDesc:
        'Authoritative records and updates remain accessible inside your CIPHER portal.',
      emailDesc:
        'Verified notification email association and consent are not connected in this build.',
      telegramDesc:
        'Scoped Telegram notification linking is independent of intake and currently unavailable.',
      whatsappDesc:
        'Verified WhatsApp notification association and consent are currently unavailable.',
      removeChannelBtn: 'Remove association',
      removeChannelConfirmTitle: 'Remove linked communication channel?',
      removeChannelConfirmBody:
        'Removing this channel association stops future deliveries to that destination. Historical records remain unaffected.',
      categoriesHeading: 'Types of updates',
      mandatoryBadge: 'Mandatory',
      commLanguageHeading: 'Notification language preference',
      commLanguageNote:
        'Separate from your interface display language; governs future outbound updates when supported.',
      consentHeading: 'Consent and privacy disclosures',
      grantConsentBtn: 'Grant consent',
      withdrawConsentBtn: 'Withdraw consent',
      unsavedChangesLabel: 'You have unsaved preference changes.',
      discardBtn: 'Discard changes',
      saveBtn: 'Save changes',
      savingBtn: 'Saving…',
      versionConflictNotice:
        'Your preferences changed elsewhere while editing. Reload the latest saved preferences before applying changes.',
      reloadLatestBtn: 'Reload latest',
      saveUncertainBody:
        'Unable to verify whether your preference changes were saved.',
      savedConfirmedNote: 'Your communication preferences have been saved.',
    },
  },
  hi: {
    shell: {
      portalLabel: 'नागरिक पोर्टल',
      workspaceSectionLabel: 'कार्यक्षेत्र',
      newReport: 'नई शिकायत',
      expandSidebar: 'नेविगेशन साइडबार खोलें',
      collapseSidebar: 'नेविगेशन साइडबार छोटा करें',
      openMenu: 'नेविगेशन मेनू खोलें',
      closeMenu: 'नेविगेशन मेनू बंद करें',
      homeNav: 'मुख्य पृष्ठ',
      grievancesNav: 'मेरी शिकायतें',
      updatesNav: 'अपडेट्स',
      updatesUnavailableAria: 'अपडेट्स (लाइव संख्या अनुपलब्ध)',
      conversationsHeading: 'संवाद',
      conversationsUnavailable: 'कनेक्शन होने तक इतिहास अनुपलब्ध है।',
      helpNav: 'सहायता व समर्थन',
      accountNav: 'खाता',
      signOutNav: 'साइन आउट',
      signingOutNav: 'साइन आउट...',
      workspaceTitles: {
        conversation: 'शिकायत दर्ज करें',
        grievances: 'मेरी शिकायतें',
        caseDetail: 'पंजीकृत शिकायत',
        updates: 'अपडेट्स',
        help: 'सहायता व समर्थन',
        profile: 'खाता',
        notFound: 'पृष्ठ नहीं मिला',
      },
      reviewDraftButton: 'ड्राफ्ट जांचें',
      draftActiveTag: 'स्थानीय ड्राफ्ट सक्रिय',
      selectLanguage: 'भाषा चुनें',
      returnToLandingAria: 'CIPHER — मुख्य सार्वजनिक पृष्ठ पर जाएं',
      searchConversationsAria: 'बातचीत खोजें',
      searchConversationsPlaceholder: 'बातचीत खोजें',
      clearSearchAria: 'खोज साफ़ करें',
      noMatchingConversations: 'कोई मेल खाने वाली बातचीत नहीं।',
      searchLimitNote: 'हाल की 50 बातचीत में से परिणाम दिखाए जा रहे हैं।',
      newConversationFallback: 'नई बातचीत',
      noSavedDrafts: 'अभी कोई सहेजी गई बातचीत नहीं है।',
      deleteConversationAction: 'बातचीत हटाएं',
      conversationActionsAria: 'बातचीत विकल्प',
      updatesNewAria: 'अपडेट (नए अपडेट प्राप्त हुए)',
      backToGrievances: 'मेरी शिकायतें',
      dateGroups: {
        today: 'आज',
        yesterday: 'कल',
        previous7Days: 'पिछले 7 दिन',
        older: 'पुरानी',
        undated: 'पूर्ववर्ती',
      },
      draftStatus: {
        saving: 'सहेजा जा रहा है',
        saved: 'सहेजा गया',
        unsaved: 'ऑफ़लाइन — असहेजे बदलाव',
        paused: 'रोका गया',
        error: 'आपके बदलाव सहेजे नहीं जा सके',
        checkingSubmission: 'आपकी शिकायत की स्थिति जांची जा रही है',
      },
    },
    welcome: {
      eyebrow: 'सुनवाई का एक शांत स्थान',
      headline: 'हर आवाज़ महत्वपूर्ण है।',
      subtitle: 'जो हुआ उसे अपने शब्दों में बताएं।',
      offlineNotice: 'ऑनलाइन सहायता सेवा अभी अनुपलब्ध है · केवल स्थानीय ड्राफ्ट',
      offlineCompact: 'स्थानीय ड्राफ्ट उपलब्ध · सबमिशन सेवा अनुपलब्ध',
      howToReport: 'रिपोर्ट कैसे करें',
      trackGrievance: 'शिकायत ट्रैक करें',
      getAssistance: 'सहायता पाएं',
      reassurance: 'सबमिट करने से पहले आप अपनी रिपोर्ट की समीक्षा कर सकते हैं।',
      emergencyLabel: 'आपातकाल: 112 पर कॉल करें',
    },
    composer: {
      inputLabel: 'अपनी समस्या अपने शब्दों में लिखें',
      placeholder: 'अपनी बात अपने शब्दों में लिखें...',
      localHint: 'ऑफ़लाइन मोड',
      connectedHint: 'भेजने के लिए Enter · नई पंक्ति के लिए Shift+Enter',
      addAttachmentAria: 'फ़ाइलें या आवाज़ जोड़ें',
      voiceAria: 'आवाज़ रिकॉर्ड करें',
      sendLocalAria: 'कथन जोड़ें',
      sendOnlineAria: 'CIPHER को भेजें',
      removeAttachmentAria: 'संलग्न फ़ाइल हटाएं',
      localChipStatus: 'जोड़ा गया',
      modeOnlineLabel: 'ऑनलाइन',
      modeOfflineLabel: 'ऑफ़लाइन',
      switchToOfflineAria: 'ऑनलाइन मोड सक्रिय है। ऑफ़लाइन मोड पर बदलने के लिए क्लिक करें',
      switchToOnlineAria: 'ऑफ़लाइन मोड सक्रिय है। ऑनलाइन मोड पर बदलने के लिए क्लिक करें',
      offlineModeUnavailableAria: 'ऑनलाइन मोड सक्रिय है। ऑफ़लाइन मोड अभी अनुपलब्ध है',
      onlineModeUnavailableAria: 'ऑफ़लाइन मोड सक्रिय है। ऑनलाइन मोड अभी अनुपलब्ध है',
    },
    conversation: {
      citizenBadgeLocal: 'ड्राफ्ट',
      citizenBadgeVoice: 'आवाज़ कथन',
      citizenStatementAria: 'आपका कथन',
      conversationLogAria: 'शिकायत संवाद',
      removedAttachmentLabel: 'हटाया गया',
      msgSending: 'भेजा जा रहा है…',
      msgAcknowledged: 'प्राप्त हुआ',
      msgProcessing: 'प्रक्रिया में',
      msgCompleted: 'भेजा गया',
      msgFailed: 'भेजा नहीं जा सका',
      msgUncertain: 'स्थिति अनिश्चित',
      msgCancelled: 'रद्द',
      linkedFilesLabel: 'संलग्न',
      offlineNoticeTitle: 'ऑनलाइन सहायता अभी अनुपलब्ध है',
      offlineNoticeBody:
        'आप अपनी रिपोर्ट लिखना जारी रख सकते हैं, फ़ाइलें जोड़ सकते हैं या तैयार होने पर समीक्षा कर सकते हैं।',
      openReviewAction: 'अपनी रिपोर्ट जांचें',
      scrollToLatest: 'नवीनतम पर जाएं',
      sessionNotice: '',
    },
    surfaces: {
      closeSurface: 'पैनल बंद करें',
      addFilesAction: 'दस्तावेज़ जोड़ें',
      addFilesDesc: 'PDF, Word, वीडियो, ऑडियो या टेक्स्ट (अधिकतम 50 MiB)',
      addImagesAction: 'फ़ोटो जोड़ें',
      addImagesDesc: 'डिवाइस से JPG, PNG, WEBP या GIF चित्र',
      recordVoiceAction: 'अपनी आवाज़ रिकॉर्ड करें',
      recordVoiceDesc: 'बोलकर अपनी बात दर्ज करें और पाठ जांचें',
      voiceEyebrow: 'आवाज़ कथन',
      voiceTitle: 'खुलकर बोलें।',
      voiceRequesting: 'माइक्रोफ़ोन अनुमति का अनुरोध…',
      voicePaused: 'रिकॉर्डिंग रुकी हुई है',
      voiceFinalizing: 'रिकॉर्डिंग तैयार हो रही है…',
      voiceListenHeading: 'अपना कथन सुनें।',
      voiceEditInvalidatedNote:
        'लिखित कथन बदलने के बाद इसे बातचीत में जोड़ने के लिए नीचे फिर से पुष्टि करना आवश्यक है।',
      voiceUnavailableNote:
        'ऑडियो आपके डिवाइस पर रहता है। स्वचालित वाक्-से-पाठ सेवा अभी अनुपलब्ध है।',
      evidenceEyebrow: 'सहायक सामग्री',
      evidenceTitle: 'संलग्न फ़ाइलें',
      evidenceSubtitle: 'अपनी रिपोर्ट से जुड़ी फ़ाइलें जोड़ें और प्रबंधित करें।',
      evidenceUnavailableNote:
        'ऑनलाइन अपलोड अभी अनुपलब्ध है। चुनी गई फ़ाइलें इस ड्राफ्ट के साथ जुड़ी रहेंगी।',
      reviewEyebrow: 'समीक्षा',
      reviewTitle: 'अपनी रिपोर्ट जांचें',
      doneStaging: 'पूर्ण',
      processingModeHeading: 'प्रोसेसिंग मोड',
      onlineModeLabel: 'ऑनलाइन मोड',
      onlineModeDesc: 'मानक क्लाउड सहायता',
      offlineModeLabel: 'ऑफ़लाइन मोड',
      offlineModeDesc: 'निजी स्थानीय सहायता',
    },
    dialogs: {
      leaveTitle: 'पोर्टल छोड़ें और असहेजा ड्राफ्ट हटाएं?',
      leaveBody:
        'आपका ड्राफ्ट केवल इस टैब की मेमोरी में है। मुख्य पृष्ठ पर जाने से दर्ज विवरण, स्थानीय फ़ाइलें और सक्रिय रिकॉर्डिंग हट जाएंगी।',
      leaveConfirm: 'हटाएं और बाहर जाएं',
      leaveCancel: 'यहीं रहें',
      newReportTitle: 'नई शिकायत शुरू करें और वर्तमान ड्राफ्ट हटाएं?',
      newReportBody:
        'आपका वर्तमान ड्राफ्ट केवल इस टैब की मेमोरी में है। नई शिकायत शुरू करने से दर्ज विवरण और स्थानीय फ़ाइलें हट जाएंगी।',
      newReportConfirm: 'नई शिकायत शुरू करें',
      newReportCancel: 'वर्तमान ड्राफ्ट रखें',
      signOutTitle: 'साइन आउट करें?',
      signOutBody:
        'आपके पास असहेजे बदलाव हैं। साइन आउट करने से वह जानकारी हट सकती है जो सहेजी नहीं गई है।',
      signOutConfirm: 'साइन आउट',
      signOutCancel: 'रद्द करें',
      signOutError: 'अभी साइन आउट नहीं हो सका। कृपया पुनः प्रयास करें।',
    },
    pages: {
      grievancesTitle: 'मेरी शिकायतें',
      grievancesSubtitle: 'CIPHER सेवाओं से प्राप्त आधिकारिक शिकायत विवरण और स्थिति।',
      grievancesUnavailableTitle: 'शिकायत इतिहास अभी अनुपलब्ध है',
      grievancesUnavailableBody:
        'बैकएंड सेवा जुड़ने पर आपकी दर्ज शिकायतें यहाँ दिखाई देंगी। कोई कृत्रिम रिकॉर्ड नहीं दिखाया जाता है।',
      updatesTitle: 'अपडेट्स',
      updatesSubtitle: 'CIPHER से आधिकारिक शिकायत स्थिति अपडेट और जानकारी अनुरोध।',
      updatesUnavailableTitle: 'सूचना सेवा अभी अनुपलब्ध है',
      updatesUnavailableBody:
        'बैकएंड सूचना सेवा जुड़ने पर आपके अपडेट्स और अपठित संख्या यहाँ दिखाई देगी।',
      helpTitle: 'सहायता के लिए यहाँ हैं।',
      helpSubtitle: 'रिपोर्टिंग प्रक्रिया, स्थानीय ड्राफ्ट गोपनीयता और नागरिक नियंत्रण को समझें।',
      helpEmergencyTitle: 'भारत में तत्काल संकट: 112 डायल करें',
      helpEmergencyBody:
        'यदि कोई घटना अभी घटित हो रही है, किसी को चोट लगी है, या आप शारीरिक खतरे में हैं, तो ऑनलाइन रिपोर्ट लिखने के बजाय तुरंत भारत की आपातकालीन सहायता सेवा (112) से संपर्क करें।',
      helpDialLabel: '112 डायल करें',
      helpFaqHeading: 'अक्सर पूछे जाने वाले प्रश्न',
      helpFaqs: [
        {
          q: 'क्या शिकायत लिखने के लिए मुझे कानून की धाराएं (BNS / IPC) जानना आवश्यक है?',
          a: 'नहीं। जो हुआ उसे टाइप करके या आवाज़ रिकॉर्ड करके अपने शब्दों में बताएं। वर्गीकरण और विभाग तय करना बैकएंड प्रक्रिया व अधिकारी समीक्षा के अधीन है।',
        },
        {
          q: 'क्या CIPHER बिना मेरी सहमति के AI से शिकायत दर्ज कर देता है?',
          a: 'नहीं। अप्रमाणित सुझाव हमेशा नागरिक-सत्यापित विवरण से अलग रहते हैं, और पंजीकरण से पहले आपकी स्पष्ट पुष्टि आवश्यक है।',
        },
        {
          q: 'क्या CIPHER पर शिकायत दर्ज करना अपने-आप FIR बन जाता है?',
          a: 'नहीं। डिजिटल शिकायत पंजीकरण एक शिकायत रिकॉर्ड है और यह अपने-आप औपचारिक FIR नहीं बनता है।',
        },
        {
          q: 'अभी मेरा ड्राफ्ट और चयनित फ़ाइलें कहाँ रखी जा रही हैं?',
          a: 'जब तक बैकएंड सेवाएं कनेक्ट नहीं हैं, आपका ड्राफ्ट और फ़ाइलें केवल इस टैब की मेमोरी में रहती हैं (रीफ़्रेश करने पर नहीं टिकतीं) और कहीं अपलोड नहीं होती हैं।',
        },
      ],
      accountTitle: 'खाता और प्राथमिकताएं',
      accountSubtitle: 'अपनी भाषा प्राथमिकता चुनें और वर्तमान सत्र स्थिति देखें।',
      notFoundTitle: 'पृष्ठ उपलब्ध नहीं है',
      returnHome: 'कार्यक्षेत्र पर लौटें',
    },
    review: {
      docEyebrow: 'नागरिक दस्तावेज़ समीक्षा',
      localDraftIdLabel: 'स्थानीय ड्राफ्ट आईडी',
      unavailableTitle: 'आधिकारिक सबमिशन और बैकएंड समीक्षा अभी अनुपलब्ध है',
      unavailableBody:
        'आप अपनी दर्ज की गई जानकारी की समीक्षा कर सकते हैं और व्यक्तिगत अपंजीकृत ड्राफ्ट सारांश सहेज सकते हैं। आधिकारिक शिकायत पंजीकरण के लिए सत्यापित बैकएंड सेवा आवश्यक है।',
      submissionPreventedTitle: 'सबमिशन रोका गया — पंजीकरण सेवा अनुपलब्ध है',
      submissionUncertainTitle: 'सबमिशन की स्थिति अनिश्चित है',
      registrationFailedTitle: 'पंजीकरण विफल रहा',
      correlationIdLabel: 'सहसंबंध आईडी',
      section1Eyebrow: '01 · आपकी शिकायत',
      section1Title: 'नागरिक द्वारा लिखा घटना सारांश',
      editSummary: 'सारांश बदलें',
      incidentDescriptionLabel: 'घटना का विवरण',
      cancel: 'रद्द करें',
      saveSummary: 'सारांश सहेजें',
      noDescriptionYet: 'अभी तक कोई विवरण दर्ज नहीं किया गया है।',
      section2Eyebrow: '02 · आपके मूल कथन',
      section2Title: 'नागरिक के मूल कथन',
      markStatementsReviewed: 'सभी कथन समीक्षित मानें',
      unreviewedNoticeSingular: 'ऊपर दिए सारांश से अलग 1 अतिरिक्त नागरिक कथन जोड़ा गया है।',
      unreviewedNoticePlural: 'अतिरिक्त नागरिक कथन ऊपर दिए सारांश से अलग जोड़े गए हैं।',
      noStatementsYet: 'अभी तक कोई क्रमिक कथन दर्ज नहीं है।',
      statementPrefix: 'कथन',
      reviewedVoiceTag: 'समीक्षित आवाज़',
      appendAction: 'जोड़ें',
      includedReviewedBadge: 'सारांश में शामिल',
      additionalBadge: 'अतिरिक्त',
      section3Eyebrow: '03 · सहायक सामग्री',
      section3Title: 'स्थानीय रूप से रखी फ़ाइलें',
      manageFiles: 'फ़ाइलें प्रबंधित करें',
      noFilesSelected: 'कोई फ़ाइल नहीं चुनी गई है।',
      localOnlyBadge: 'केवल स्थानीय',
      section4Eyebrow: '04 · समीक्षा और पुष्टि',
      smsUpdates: 'SMS अपडेट्स',
      whatsappUpdates: 'WhatsApp अपडेट्स',
      emailUpdates: 'ईमेल अपडेट्स',
      classificationLabel: 'वर्गीकरण व विभाग निर्धारण:',
      classificationUnavailable: 'बैकएंड समीक्षा जुड़ने तक अनुपलब्ध।',
      firNotice:
        'CIPHER पर शिकायत दर्ज करना अपने-आप औपचारिक प्रथम सूचना रिपोर्ट (FIR) नहीं बनता है।',
      confirmCheckboxDesc:
        'पंजीकरण का प्रयास करने से पहले नागरिक की स्पष्ट पुष्टि आवश्यक है।',
      confirmValidationHint: 'कृपया पहले ऊपर दिए गए पुष्टि बॉक्स की समीक्षा कर टिक करें।',
      confirmationInvalidatedNotice:
        'पिछली पुष्टि के बाद आपकी शिकायत विवरण या फ़ाइलों में बदलाव हुआ है। कृपया पुनः समीक्षा कर पुष्टि करें।',
      exportLocalDraft: 'स्थानीय ड्राफ्ट सहेजें (.txt)',
      exportedLocalDraft: 'सहेजा गया (.txt)',
      discardDraft: 'ड्राफ्ट हटाएं',
      submissionUnavailableBtn: 'सबमिशन अनुपलब्ध (बैकएंड नहीं)',
      registeredBadge: 'पंजीकृत',
      statusLabel: 'स्थिति',
      departmentLabel: 'विभाग',
      pendingAssignment: 'आवंटन लंबित',
      closeBtn: 'बंद करें',
      discardDialogTitle: 'यह असहेजा ड्राफ्ट हटाएं?',
      discardDialogBody:
        'आपका ड्राफ्ट केवल इस टैब की मेमोरी में है। हटाने पर आपके कथन, स्थानीय फ़ाइलें और सक्रिय रिकॉर्डिंग स्थायी रूप से हट जाएंगे।',
      discardDialogConfirm: 'ड्राफ्ट हटाएं',
      discardDialogCancel: 'ड्राफ्ट रखें',
      formalReviewEyebrow: 'औपचारिक समीक्षा',
      formalReviewTitle: 'अपनी शिकायत की समीक्षा करें',
      formalReviewSubtitle:
        'पुष्टि करने से पहले जांच लें कि आपकी रिपोर्ट वही दर्शाती है जो आप कहना चाहते हैं।',
      statusReviewedLocally: 'स्थानीय रूप से समीक्षित',
      statusChangesRequireReview: 'बदलाव की समीक्षा आवश्यक',
      statusLocalDraft: 'स्थानीय ड्राफ्ट',
      statusRegistrationUnavailable: 'आधिकारिक सबमिशन अनुपलब्ध',
      section4ContactEyebrow: '04 · संपर्क व सूचना प्राथमिकताएं',
      section4ContactTitle: 'वैकल्पिक नागरिक सूचना माध्यम',
      contactChannelUnverifiedNote:
        'बैकएंड संपर्क सत्यापन जुड़ने तक माध्यम वितरण असत्यापित रहता है।',
      contactNoneSelected: 'इस ड्राफ्ट में कोई सूचना माध्यम नहीं चुना गया है।',
      section5Eyebrow: '05 · समीक्षा आवश्यकताएं व प्रकटीकरण',
      section5Title: 'स्थानीय तैयारी व प्रणाली सीमाएं',
      reqLocalHeading: 'स्थानीय आवश्यकताएं',
      reqBackendHeading: 'बैकएंड-आधारित आवश्यकताएं (अनुपलब्ध)',
      reqInfoHeading: 'जानकारीपूर्ण सूचनाएं',
      reqMissingNarrative: 'पुष्टि से पहले शिकायत विवरण लिखें या शामिल करें।',
      reqBackendUnavailable:
        'आप अपनी रिपोर्ट की स्थानीय समीक्षा कर सकते हैं। आधिकारिक पंजीकरण और स्वचालित जांच अभी अनुपलब्ध हैं।',
      reqTabMemoryDisclosure:
        'यह ड्राफ्ट केवल इस टैब की मेमोरी में है; पृष्ठ रीफ़्रेश या बंद करने पर हट सकता है।',
      reqLocalReviewNotSubmission:
        'स्थानीय समीक्षा पुष्टि ड्राफ्ट में आपकी सहमति दर्ज करती है; यह शिकायत पंजीकरण नहीं है।',
      section6Eyebrow: '06 · स्पष्ट नागरिक पुष्टि',
      section6Title: 'रिपोर्ट की सटीकता की पुष्टि करें',
      confirmationCheckboxLabel:
        'मैंने इस रिपोर्ट की जानकारी की समीक्षा कर ली है और पुष्टि करता/करती हूँ कि मैं यही सबमिट करना चाहता/चाहती हूँ।',
      reviewedLocallyStatus: 'स्थानीय रूप से समीक्षित (संशोधन',
      confirmLocalReviewHint: 'स्थानीय समीक्षा पूर्ण हुई। आधिकारिक सबमिशन अभी अनुपलब्ध है।',
      viewInConversationAction: 'बातचीत में देखें',
      localFileNotUploaded: 'स्थानीय फ़ाइल — अपलोड नहीं हुई',
      narrativeConflictNotice:
        'आपके संपादन के दौरान मूल सारांश बदल गया। आगे बढ़ने का विकल्प चुनें:',
      narrativeConflictKeep: 'मेरे बदलाव रखें',
      narrativeConflictLoadLatest: 'नवीनतम लोड करें',
      submittingTitle: 'आपकी शिकायत दर्ज की जा रही है',
      submittingBody: 'पंजीकरण अनुरोध संसाधित होने तक कृपया प्रतीक्षा करें।',
      uncertainTitle: 'पंजीकरण की स्थिति की पुष्टि नहीं हो सकी।',
      uncertainBody:
        'संभव है आपका अनुरोध प्राप्त हो गया हो। स्थिति जांचे बिना दोबारा सबमिट करने से दोहरी शिकायत बन सकती है।',
      reconcilingTitle: 'पंजीकरण स्थिति जांची जा रही है',
      reconciliationUnavailableNote: 'आधिकारिक स्थिति जांच सेवा अभी अनुपलब्ध है।',
      reconcileAction: 'पंजीकरण स्थिति जांचें',
      receiptEyebrow: 'पंजीकरण रसीद',
      receiptHeading: 'आपकी शिकायत पंजीकृत हो गई है',
      receiptSubtitle:
        'भविष्य के संवाद और स्थिति अपडेट के लिए अपना शिकायत संदर्भ सुरक्षित रखें।',
      referenceLabel: 'आधिकारिक शिकायत संदर्भ',
      copyRefBtn: 'संदर्भ कॉपी करें',
      copiedRefBtn: 'कॉपी हो गया',
      copyRefFailed: 'क्लिपबोर्ड उपलब्ध नहीं है। कृपया संदर्भ स्वयं कॉपी करें।',
      registeredAtLabel: 'पंजीकरण समय',
      startNewReportBtn: 'नई शिकायत शुरू करें',
      receiptNonFirNote:
        'पंजीकरण CIPHER शिकायत रिकॉर्ड बनाता है। यह अपने-आप औपचारिक FIR या कानूनी निर्णय नहीं है।',
      receiptSealNote:
        'यह संस्थागत चिह्न एक सत्यापित प्रणाली पंजीकरण रिकॉर्ड की पुष्टि करता है।',
      viewGrievanceBtn: 'शिकायत देखें',
      viewGrievanceUnavailableNote:
        'लाइव केस कार्यक्षेत्र सेवा अभी अनुपलब्ध है। आपका आधिकारिक संदर्भ ऊपर सुरक्षित है।',
    },
    evidence: {
      replaceFileAria: 'सहायक फ़ाइल बदलें',
      dismiss: 'बंद करें',
      selectFilesAria: 'सहायक फ़ाइलें चुनें',
      selectImagesPrompt: 'अपने डिवाइस से चित्र चुनें (JPG, PNG, WEBP, GIF)',
      selectAllFilesPrompt: 'स्थानीय रूप से रखने के लिए अपने डिवाइस से फ़ाइलें चुनें',
      limitAndRejectedHint: 'अधिकतम 50 MiB प्रति फ़ाइल · SVG व निष्पादन फ़ाइलें अस्वीकृत',
      chooseFiles: 'फ़ाइलें चुनें',
      locallySelectedHeading: 'स्थानीय रूप से चुनी गई फ़ाइलें',
      selectedLocallyMeta: 'स्थानीय रूप से चयनित (अपलोड नहीं)',
      localOnlyBadge: 'केवल स्थानीय',
      linkedToStatementBadge: 'कथन से संलग्न',
      replaceFileTitle: 'फ़ाइल बदलें',
      removeFileTitle: 'फ़ाइल हटाएं',
      fileDescAriaPrefix: 'फ़ाइल विवरण:',
      fileDescPlaceholder: 'इस फ़ाइल के बारे में वैकल्पिक टिप्पणी...',
      emptyTitle: 'सहायक प्रमाण',
      emptyBody: 'आप अपनी शिकायत स्पष्ट करने वाली फ़ाइलें जोड़ सकते हैं।',
      metadataDateAdded: 'ड्राफ्ट में जोड़ा गया',
      metadataLastModified: 'ब्राउज़र द्वारा फ़ाइल संशोधन तिथि',
      metadataTypeLabel: 'रिपोर्ट किया प्रकार',
      metadataSizeLabel: 'फ़ाइल आकार',
      localOnlyStatus: 'स्थानीय ड्राफ्ट में उपलब्ध · अपलोड नहीं',
      checksumLabel: 'स्थानीय SHA-256 चेकसम',
      checksumComputeBtn: 'स्थानीय SHA-256 जांचें',
      checksumComputing: 'गणना हो रही है…',
      checksumTooLarge: 'मेमोरी सुरक्षा हेतु स्थानीय SHA-256 जांच 25 MiB तक की फ़ाइलों तक सीमित है।',
      checksumUnsupported: 'इस ब्राउज़र में Web Crypto SHA-256 उपलब्ध नहीं है।',
      checksumNote:
        'चेकसम केवल इन फ़ाइल बाइट्स की पहचान करता है। यह प्रमाण की प्रामाणिकता या स्रोत सत्यापित नहीं करता।',
      descLabel: 'यह प्रमाण आपकी शिकायत से कैसे संबंधित है?',
      descEditBtn: 'टिप्पणी बदलें',
      descSaveBtn: 'सहेजें',
      descCancelBtn: 'रद्द करें',
      descEmpty: 'अभी तक कोई नागरिक टिप्पणी नहीं जोड़ी गई है।',
      assocHeading: 'संबंधित नागरिक कथन और शिकायत',
      assocGrievanceLabel: 'शिकायत-स्तरीय सहायक प्रमाण के रूप में जोड़ें',
      assocStatementsEmpty: 'कथन से जोड़ने के लिए पहले बातचीत में कथन जोड़ें।',
      assocStatementPrefix: 'कथन',
      replacementHistoryHeading: 'स्थानीय प्रतिस्थापन इतिहास',
      replacementHistoryNote: 'इस असहेजे ड्राफ्ट में बदले गए स्थानीय फ़ाइल नाम दर्शाता है।',
      replacedFromPrefix: 'बदली गई फ़ाइल:',
      removeConfirmTitle: 'क्या इस प्रमाण फ़ाइल को स्थानीय ड्राफ्ट से हटाएं?',
      removeConfirmBody:
        'इससे फ़ाइल और उसके स्थानीय संबंध हट जाएंगे। पिछली समीक्षा पुष्टि को फिर से जांचना होगा।',
      removeConfirmBtn: 'ड्राफ्ट से हटाएं',
      removeCancelBtn: 'फ़ाइल रखें',
      inspectAriaPrefix: 'जांचें:',
      zoomInAria: 'चित्र बड़ा करें',
      zoomOutAria: 'चित्र छोटा करें',
      zoomResetAria: 'ज़ूम रीसेट करें',
      fitViewLabel: 'फ़िट',
      previewUnavailable: 'इस फ़ाइल प्रकार के लिए इनलाइन पूर्वावलोकन उपलब्ध नहीं है।',
      previewDecodeError: 'यह फ़ाइल स्थानीय रूप से नहीं खोली जा सकी। फ़ाइल विवरण सुरक्षित है।',
      textPreviewTruncated: 'सादे पाठ के पहले 32 KiB दिखाए जा रहे हैं।',
      loadingTextPreview: 'पाठ पूर्वावलोकन लोड हो रहा है…',
    },
    voice: {
      languageLabel: 'भाषा',
      voiceLangGroupAria: 'आवाज़ रिपोर्टिंग भाषा',
      startRecordingAria: 'आवाज़ रिकॉर्डिंग शुरू करें',
      stopRecordingAria: 'आवाज़ रिकॉर्डिंग रोकें',
      resumeRecordingAria: 'आवाज़ रिकॉर्डिंग फिर शुरू करें',
      startRecordingBtn: 'रिकॉर्डिंग शुरू करें',
      pauseBtn: 'रोकें',
      resumeBtn: 'जारी रखें',
      stopAndReviewBtn: 'रोकें व जांचें',
      discardBtn: 'हटाएं',
      browserSpeechOptInLabel: 'वैकल्पिक ब्राउज़र वाक्-से-पाठ सहायता',
      browserSpeechOptInDesc:
        'आपके ब्राउज़र की SpeechRecognition API का उपयोग करता है (ऑडियो ब्राउज़र प्रदाता तक जा सकता है, CIPHER तक नहीं)।',
      recordedAudioHeading: 'रिकॉर्ड किया गया ऑडियो सुनें',
      noPlayableAudio: 'इस प्रयास के लिए कोई चलाने योग्य ऑडियो उपलब्ध नहीं है।',
      writtenStatementLabel: 'लिखित कथन (जो कहा उसे जांचें या लिखें)',
      originBrowserSpeech: 'ब्राउज़र वाक् प्रतिलेख (असत्यापित)',
      originCitizenCorrected: 'नागरिक द्वारा संपादित प्रतिलेख (असत्यापित)',
      originManual: 'नागरिक द्वारा लिखित (असत्यापित)',
      originNotConfirmed: 'अभी तक पुष्टि नहीं',
      transcriptPlaceholder:
        'यदि स्वचालित वाक् सहायता उपयोग नहीं हुई या पाठ नहीं बना, तो अपना कथन यहाँ लिखें...',
      confirmedOnlyNote:
        'केवल नीचे आपके द्वारा समीक्षा और पुष्टि किया गया पाठ ही आपकी स्थानीय बातचीत में जोड़ा जाएगा।',
      existingDescriptionLegend: 'आपके ड्राफ्ट में पहले से घटना का विवरण मौजूद है',
      applyStatementOnly: 'अलग नागरिक कथन के रूप में जोड़ें',
      applyAppendBelow: 'मौजूदा विवरण के नीचे जोड़ें',
      confirmCheckboxLabel:
        'मैंने इस लिखित कथन की समीक्षा कर ली है और पुष्टि करता/करती हूँ कि यह वही है जो मैं अपने ड्राफ्ट में जोड़ना चाहता/चाहती हूँ।',
      voiceInputLabel: 'वॉइस इनपुट',
      statusListening: 'सुन रहे हैं',
      statusProcessing: 'लिप्यंतरण हो रहा है…',
      statusCompleted: 'लिप्यंतरण तैयार है',
      instructionListening: 'अपनी पसंदीदा भाषा में स्वाभाविक रूप से बोलें।',
      instructionPaused: 'रिकॉर्डिंग रुकी हुई है। तैयार होने पर फिर से शुरू करें।',
      instructionProcessing: 'आपके बोलने को संपादन योग्य कथन में बदला जा रहा है।',
      instructionError: 'माइक्रोफ़ोन अनुमति जांचें या पुनः प्रयास करें।',
      discardConfirmTitle: 'वॉइस रिकॉर्डिंग हटाएं?',
      discardConfirmBody: 'आपकी वर्तमान रिकॉर्डिंग हटा दी जाएगी और वापस नहीं लाई जा सकेगी।',
      discardConfirmAction: 'रिकॉर्डिंग हटाएं',
    },
    document: {
      accessButtonLabel: 'दस्तावेज़',
      accessButtonAriaOpen: 'जीवंत दस्तावेज़ बंद करें',
      accessButtonAriaClosed: 'जीवंत दस्तावेज़ खोलें',
      unseenUpdateLabel: 'दस्तावेज़ अपडेट हुआ',
      eyebrow: 'जीवंत दस्तावेज़',
      title: 'आपकी शिकायत',
      notSubmittedNote: 'केवल स्थानीय ड्राफ्ट · इस टैब की मेमोरी में · अभी सबमिट नहीं हुआ',
      closePanelAria: 'जीवंत दस्तावेज़ पैनल बंद करें',
      statusLocalDraft: 'स्थानीय ड्राफ्ट',
      statusChangesRequireReview: 'बदलाव की समीक्षा आवश्यक',
      statusReviewedLocally: 'स्थानीय रूप से समीक्षित',
      sec1Eyebrow: '01 — शिकायत विवरण',
      sec1Title: 'नागरिक-नियंत्रित घटना विवरण',
      narrativeProvenanceEdited: 'आप द्वारा संपादित · मूल कथन नीचे सुरक्षित हैं',
      narrativeProvenanceFromStatements: 'आपके कथन से प्रारंभ · मूल पाठ नीचे सुरक्षित है',
      narrativeEmpty: 'अभी तक कोई शिकायत विवरण नहीं जोड़ा गया है।',
      editBtn: 'संपादित करें',
      saveBtn: 'सहेजें',
      cancelBtn: 'रद्द करें',
      narrativeInputLabel: 'शिकायत विवरण पाठ',
      conflictNotice:
        'आपके संपादन के दौरान मूल सारांश बदल गया। आगे बढ़ने का विकल्प चुनें:',
      conflictKeepMine: 'मेरे बदलाव रखें',
      conflictLoadLatest: 'नवीनतम लोड करें',
      sec2Eyebrow: '02 — मूल कथन',
      sec2Title: 'क्रमिक नागरिक स्रोत रिकॉर्ड',
      statementsEmpty: 'आपके स्वीकृत कथन यहाँ दिखाई देंगे।',
      modalityWritten: 'लिखित कथन',
      modalityVoice: 'समीक्षित आवाज़ कथन',
      showMore: 'पूरा पाठ पढ़ें',
      showLess: 'कम दिखाएं',
      viewInConversation: 'बातचीत में देखें',
      appendToNarrative: 'विवरण में शामिल करें',
      incorporatedBadge: 'विवरण में शामिल',
      unreviewedBadge: 'समीक्षा आवश्यक',
      removedFilesPrefix: 'ड्राफ्ट से हटाई गई फ़ाइलें:',
      sec3Eyebrow: '03 — सहायक प्रमाण',
      sec3Title: 'स्थानीय रूप से रखी फ़ाइलें',
      evidenceEmpty: 'कोई सहायक प्रमाण नहीं जोड़ा गया है।',
      manageEvidenceBtn: 'फ़ाइलें प्रबंधित करें',
      linkedToStatementPrefix: 'कथन के साथ संलग्न',
      unassignedEvidence: 'ड्राफ्ट में रखी है (अभी किसी कथन से जुड़ी नहीं)',
      replacedPreviousPrefix: 'पिछली स्थानीय फ़ाइल बदली गई:',
      localOnlyStatus: 'केवल स्थानीय (अपलोड नहीं)',
      sec4Eyebrow: '04 — समीक्षा आवश्यकताएं',
      sec4Title: 'स्थानीय समीक्षा जांच सूची',
      reqMissingNarrative: 'सबमिशन समीक्षा से पहले शिकायत विवरण जोड़ें या लिखें।',
      reqUnreviewedSingular: '1 अतिरिक्त नागरिक कथन की समीक्षा आवश्यक है।',
      reqUnreviewedPlural: 'अतिरिक्त नागरिक कथनों की समीक्षा आवश्यक है।',
      reqConfirmationInvalidated: 'पुष्टि के बाद दस्तावेज़ बदला है — पुनः पुष्टि आवश्यक है।',
      reqConfirmationNeeded: 'पंजीकरण से पहले नागरिक की स्पष्ट पुष्टि आवश्यक है।',
      reqConfirmedLocally: 'वर्तमान संशोधन के लिए स्थानीय रूप से समीक्षित और पुष्ट।',
      reqSubmissionUnavailable:
        'आधिकारिक सबमिशन और स्वचालित विश्लेषण अनुपलब्ध है (बैकएंड कनेक्ट नहीं है)।',
      contactPrefsHeading: 'ड्राफ्ट में अपडेट प्राथमिकताएं',
      openReviewBtn: 'समीक्षा व पुष्टि करें',
      exportDraftBtn: 'ड्राफ्ट सहेजें (.txt)',
      exportedDraftBtn: 'सहेजा गया (.txt)',
      announceAvailable: 'आपका जीवंत दस्तावेज़ अब उपलब्ध है।',
      announceStatementAdded: 'आपके जीवंत दस्तावेज़ में नया नागरिक कथन जोड़ा गया।',
      announceNarrativeUpdated: 'जीवंत दस्तावेज़ में शिकायत विवरण अपडेट हुआ।',
      announceEvidenceUpdated: 'जीवंत दस्तावेज़ में सहायक प्रमाण अपडेट हुआ।',
      announceReviewUpdated: 'दस्तावेज़ की समीक्षा स्थिति अपडेट हुई।',
      overlayDialogTitle: 'जीवंत दस्तावेज़ — आपकी शिकायत',
      returnToConversation: 'बातचीत पर लौटें',
    },
    cases: {
      states: {
        unauthenticatedTitle: 'प्रमाणीकरण आवश्यक है',
        forbiddenTitle: 'पहुंच अस्वीकृत',
      },
      library: {
        eyebrow: 'शिकायत पुस्तकालय',
        loadingTitle: 'शिकायत रिकॉर्ड जांचे जा रहे हैं',
        loadingBody: 'CIPHER से अधिकृत शिकायत इतिहास प्राप्त किया जा रहा है।',
        errorTitle: 'शिकायतें प्राप्त नहीं की जा सकीं',
        queryErrorBody: 'शिकायत रिकॉर्ड प्राप्त करने में त्रुटि हुई।',
        malformedResponse: 'सेवा से अमान्य शिकायत सूची प्रारूप प्राप्त हुआ।',
        emptyTitle: 'कोई शिकायत नहीं मिली',
        emptyBody: 'आपके सत्र के लिए कोई पंजीकृत शिकायत नहीं मिली।',
        staleNotice: 'पिछले लोड किए गए रिकॉर्ड दिखाए जा रहे हैं; ताज़ा रीफ़्रेश पूरा नहीं हो सका।',
        searchPlaceholder: 'संदर्भ, स्थिति या सारांश से लोड की गई शिकायतें खोजें',
        sortLabel: 'क्रम',
        sortNewest: 'नवीनतम',
        sortOldest: 'सबसे पुरानी',
        localFilterScopeNote: 'खोज और क्रम केवल इस दृश्य में लोड किए गए रिकॉर्ड पर लागू होते हैं।',
        noFilterMatchesTitle: 'लोड की गई सूची में कोई मिलान नहीं',
        noFilterMatchesBody: 'लोड की गई शिकायतें देखने के लिए फ़िल्टर साफ़ करें या बदलें।',
        clearSearchBtn: 'फ़िल्टर साफ़ करें',
        openCaseAction: 'केस खोलें',
        loadMoreBtn: 'पुरानी शिकायतें लोड करें',
        loadingMoreBtn: 'लोड हो रहा है…',
        localDraftBadge: 'अपंजीकृत स्थानीय ड्राफ्ट (केवल मेमोरी में)',
        inspectDraftBtn: 'ड्राफ्ट जांचें',
        localDraftNote: 'यह स्थानीय ड्राफ्ट आधिकारिक शिकायत के रूप में पंजीकृत नहीं है। संलग्न स्थानीय फ़ाइलें:',
      },
      workspace: {
        eyebrow: 'आपका केस',
        backToLibrary: 'मेरी शिकायतों पर लौटें',
        refreshBtn: 'रीफ़्रेश करें',
        refreshingBtn: 'रीफ़्रेश हो रहा है…',
        retryBtn: 'पुनः प्रयास करें',
        untitledHeading: 'पंजीकृत शिकायत रिकॉर्ड',
        copyBtn: 'संदर्भ कॉपी करें',
        copiedBtn: 'कॉपी हो गया',
        copyFailedNote: 'क्लिपबोर्ड उपलब्ध नहीं है। कृपया संदर्भ स्वयं कॉपी करें।',
        registeredAtLabel: 'पंजीकरण समय',
        departmentLabel: 'विभाग',
        departmentUndisclosed: 'अभी घोषित नहीं',
        categoryLabel: 'श्रेणी',
        categoryUndisclosed: 'निर्दिष्ट नहीं',
        locationLabel: 'स्थान',
        loadingTitle: 'शिकायत रिकॉर्ड लोड हो रहा है',
        loadingBody: 'आधिकारिक केस विवरण और जीवनचक्र स्थिति प्राप्त की जा रही है।',
        unavailableTitle: 'केस कार्यक्षेत्र अभी अनुपलब्ध है',
        errorTitle: 'यह शिकायत लोड नहीं हो सकी',
        caseNotFoundTitle: 'शिकायत रिकॉर्ड नहीं मिला',
        caseNotFoundBody: 'आपके खाते के लिए इस संदर्भ से मेल खाने वाली कोई अधिकृत शिकायत नहीं मिली।',
        malformedResponse: 'सेवा से प्राप्त केस रिकॉर्ड अपूर्ण या अमान्य था।',
        staleNotice: 'रीफ़्रेश विफल होने के कारण पिछली लोड की गई केस जानकारी दिखाई जा रही है।',
        invalidReferenceTitle: 'अमान्य शिकायत संदर्भ',
        invalidReferenceBody: 'इस URL में मान्य आधिकारिक शिकायत संदर्भ पहचानकर्ता नहीं है।',
        localDraftRouteTitle: 'स्थानीय ड्राफ्ट का केस कार्यक्षेत्र नहीं होता',
        localDraftRouteBody:
          'यह पहचानकर्ता एक अपंजीकृत स्थानीय ब्राउज़र ड्राफ्ट का है। केवल आधिकारिक रूप से पंजीकृत शिकायतें केस कार्यक्षेत्र में खुलती हैं।',
        sectionTabsAria: 'केस अनुभाग',
        tabOverview: 'अवलोकन',
        tabJourney: 'यात्रा',
        tabEvidence: 'प्रमाण',
        tabCommunication: 'संवाद',
        tabResolution: 'निर्णय',
        narrativeEyebrow: 'पंजीकृत रिकॉर्ड',
        narrativeHeading: 'पंजीकृत शिकायत विवरण',
        readOnlyRecordBadge: 'आधिकारिक केवल-पठनीय रिकॉर्ड',
        nonFirDisclosure:
          'CIPHER पर आधिकारिक शिकायत पंजीकरण अपने-आप औपचारिक FIR या कानूनी निर्णय नहीं बनता है।',
        evidenceCountSuffix: 'पंजीकृत प्रमाण फ़ाइल(फ़ाइलें) इस केस से जुड़ी हैं।',
        seeEvidenceTabNote: 'पंजीकृत प्रमाण स्थिति और विवरण देखें।',
        openEvidenceTabBtn: 'प्रमाण देखें',
        commsCountSuffix: 'आधिकारिक या नागरिक संवाद प्रविष्टियाँ दर्ज हैं।',
        seeCommsTabNote: 'केस संदेश और विभागीय जानकारी अनुरोध देखें।',
        openCommsTabBtn: 'संवाद देखें',
        lazyLoading: 'केस कार्यक्षेत्र लोड हो रहा है…',
      },
      journey: {
        eyebrow: 'स्वर्णिम यात्रा',
        heading: 'केस जीवनचक्र',
        subtitle: 'CIPHER द्वारा आधिकारिक क्रम में दर्ज वास्तविक केस घटनाएं।',
        loadingTitle: 'केस यात्रा लोड हो रही है',
        loadingBody: 'पुष्ट जीवनचक्र घटनाओं का अनुरोध किया जा रहा है।',
        unavailableTitle: 'केस यात्रा अनुपलब्ध है',
        errorTitle: 'केस यात्रा लोड नहीं हो सकी',
        emptyTitle: 'अभी तक कोई घटना दर्ज नहीं है',
        emptyBody: 'केस आगे बढ़ने पर पुष्ट घटनाएं यहाँ दिखाई देंगी।',
        officialEventBadge: 'आधिकारिक घटना',
        citizenProvidedBadge: 'नागरिक अपडेट',
        loadOlderBtn: 'पुरानी घटनाएं लोड करें',
        loadingMoreBtn: 'लोड हो रहा है…',
      },
      evidence: {
        eyebrow: 'पंजीकृत प्रमाण',
        heading: 'संबंधित केस फ़ाइलें',
        subtitle: 'इस शिकायत के साथ पंजीकृत केवल-पठनीय प्रमाण रिकॉर्ड।',
        loadingTitle: 'पंजीकृत प्रमाण लोड हो रहे हैं',
        loadingBody: 'पंजीकृत प्रमाण मेटाडेटा प्राप्त किया जा रहा है।',
        unavailableTitle: 'पंजीकृत प्रमाण अनुपलब्ध हैं',
        errorTitle: 'पंजीकृत प्रमाण लोड नहीं हो सके',
        emptyTitle: 'कोई पंजीकृत प्रमाण संलग्न नहीं है',
        emptyBody: 'इस शिकायत रिकॉर्ड के साथ अभी कोई फ़ाइल पंजीकृत नहीं है।',
        inspectBtn: 'जांचें',
        inspectModalTitle: 'पंजीकृत प्रमाण निरीक्षण',
        registeredReadOnlyBadge: 'पंजीकृत रिकॉर्ड (केवल-पठनीय)',
        evidenceIdLabel: 'सर्वर प्रमाण आईडी',
        mimeTypeLabel: 'फ़ाइल प्रकार व आकार',
        uploadedAtLabel: 'दर्ज समय',
        citizenNoteLabel: 'नागरिक टिप्पणी',
        readOnlyIntegrityNote:
          'पंजीकृत प्रमाण को ब्राउज़र से चुपचाप बदला या हटाया नहीं जा सकता।',
        pdfMetadataOnlyNote:
          'ब्राउज़र सुरक्षा के लिए PDF दस्तावेज़ यहाँ केवल मेटाडेटा रिकॉर्ड के रूप में दिखाए जाते हैं।',
        previewUnavailableNote:
          'इस पंजीकृत आइटम के लिए कोई अधिकृत इनलाइन पूर्वावलोकन URL प्रदान नहीं किया गया।',
        previewDecodeError: 'यह मीडिया आइटम ब्राउज़र पूर्वावलोकन में खोला नहीं जा सका।',
        openAuthorizedFileBtn: 'अधिकृत फ़ाइल खोलें',
      },
      communication: {
        requestsEyebrow: 'कार्रवाई आवश्यक',
        requestsHeading: 'जानकारी अनुरोध',
        noInfoRequests: 'कोई लंबित विभागीय जानकारी अनुरोध नहीं है।',
        requestOpenBadge: 'खुला अनुरोध',
        requestAnsweredBadge: 'उत्तर दिया गया',
        requestClosedBadge: 'बंद',
        officialSenderFallback: 'विभागीय डेस्क',
        duePrefix: 'अंतिम तिथि:',
        respondActionBtn: 'अनुरोध का उत्तर दें',
        eyebrow: 'केस पत्राचार',
        heading: 'संवाद लॉग',
        loadingTitle: 'केस संवाद लोड हो रहा है',
        loadingBody: 'नागरिक और विभागीय पत्राचार प्राप्त किया जा रहा है।',
        unavailableTitle: 'केस संवाद अनुपलब्ध है',
        errorTitle: 'संवाद लोड नहीं हो सका',
        emptyTitle: 'अभी तक कोई पत्राचार दर्ज नहीं है',
        emptyBody: 'आधिकारिक विभागीय संदेश और नागरिक उत्तर यहाँ दिखाई देंगे।',
        senderCitizenBadge: 'नागरिक',
        senderDepartmentBadge: 'विभागीय डेस्क',
        senderSystemBadge: 'आधिकारिक सूचना',
        loadMoreBtn: 'अधिक पत्राचार लोड करें',
        loadingMoreBtn: 'लोड हो रहा है…',
        composerEyebrow: 'अतिरिक्त प्रतिक्रिया',
        composerUnavailableBody:
          'इस केस स्थिति के लिए अतिरिक्त प्रतिक्रिया भेजना अभी अनुपलब्ध या अनुमत नहीं है।',
        respondingToPrefix: 'उत्तर विषय:',
        clearTargetBtn: 'चयन हटाएं',
        uncertainTitle: 'प्रतिक्रिया भेजने की स्थिति अनिश्चित है',
        uncertainBody:
          'तुरंत दोबारा न भेजें। पहले जांचें कि सर्वर को आपका पिछला उत्तर प्राप्त हुआ या नहीं।',
        reconcileBtn: 'सबमिशन स्थिति जांचें',
        dismissWarningBtn: 'हटाएं',
        composerLabel: 'अतिरिक्त स्पष्टीकरण या उत्तर',
        composerPlaceholder: 'इस शिकायत के लिए मांगा गया सादा-पाठ स्पष्टीकरण लिखें...',
        stagedFilesHeading: 'स्थानीय अतिरिक्त फ़ाइलें (अभी भेजी नहीं गईं)',
        stagedNotRegisteredBadge: 'स्थानीय रूप से रखी',
        removeStagedAria: 'अतिरिक्त स्थानीय फ़ाइल हटाएं',
        stagedNotePlaceholder: 'इस फ़ाइल के बारे में वैकल्पिक टिप्पणी',
        attachFileBtn: 'अतिरिक्त फ़ाइल संलग्न करें',
        attachmentsNotAuthorizedNote:
          'फ़ाइल संलग्नक केवल तब सक्षम होते हैं जब केस डेस्क द्वारा मांगे या अनुमत हों।',
        submittingBtn: 'उत्तर भेजा जा रहा है…',
        submitBtn: 'उत्तर भेजें',
      },
      resolution: {
        sectionEyebrow: 'आधिकारिक परिणाम',
        sectionHeading: 'निर्णय व समाधान',
        sectionSubtitle: 'अपनी शिकायत का आधिकारिक परिणाम और उपलब्ध अगले कदम देखें।',
        loadingTitle: 'निर्णय रिकॉर्ड लोड हो रहा है',
        loadingBody: 'आधिकारिक निर्णय विवरण और अधिकृत कार्रवाइयां प्राप्त की जा रही हैं।',
        unavailableTitle: 'आधिकारिक निर्णय जानकारी अभी अनुपलब्ध है',
        unavailableBody:
          'अधिकृत केस सेवा जुड़ने पर निर्णय विवरण और उपलब्ध अनुवर्ती विकल्प यहाँ दिखाई देंगे।',
        errorTitle: 'निर्णय विवरण लोड नहीं हो सका',
        emptyTitle: 'अभी तक कोई निर्णय रिकॉर्ड उपलब्ध नहीं है',
        emptyBody: 'इस शिकायत के लिए अभी तक कोई आधिकारिक निर्णय दर्ज नहीं किया गया है।',
        staleNotice: 'पिछले लोड किए गए निर्णय विवरण दिखाए जा रहे हैं; ताज़ा रीफ़्रेश पूरा नहीं हो सका।',
        malformedResponse: 'सेवा से प्राप्त निर्णय डेटा अपूर्ण या अमान्य था।',
        viewResolutionBtn: 'निर्णय देखें',
        officialOutcomeEyebrow: 'आधिकारिक परिणाम',
        defaultDecisionTitle: 'आधिकारिक निर्णय',
        currentVersionBadge: 'वर्तमान निर्णय',
        historicalVersionBadge: 'ऐतिहासिक निर्णय',
        versionPrefix: 'संस्करण',
        inspectingHistoricalNotice:
          'आप एक पुराना निर्णय संस्करण देख रहे हैं। वर्तमान अनुवर्ती कार्रवाइयां केवल वर्तमान निर्णय पर लागू होती हैं।',
        returnCurrentDecisionBtn: 'वर्तमान निर्णय देखें',
        decisionStatementLabel: 'आधिकारिक निर्णय कथन',
        issuingAuthorityLabel: 'निर्णय जारीकर्ता प्राधिकारी',
        authorityUndisclosed: 'घोषित नहीं',
        issuedAtLabel: 'जारी होने का समय',
        dateUndisclosed: 'निर्दिष्ट नहीं',
        decisionRefLabel: 'निर्णय संदर्भ',
        reasoningHeading: 'निर्णय के पीछे का तर्क',
        noReasoningProvided: 'उपलब्ध रिकॉर्ड में कोई अतिरिक्त तर्क प्रदान नहीं किया गया है।',
        policyRefsLabel: 'संदर्भित नीतियां',
        recordedActionsHeading: 'दर्ज कार्रवाइयां',
        obligationsHeading: 'नागरिक हेतु शेष दायित्व',
        obligationPendingBadge: 'कार्रवाई आवश्यक',
        obligationCompletedBadge: 'पूर्ण',
        obligationUnknownBadge: 'स्थिति अघोषित',
        dueByPrefix: 'अंतिम तिथि:',
        documentsHeading: 'आधिकारिक दस्तावेज़',
        documentsLoadingTitle: 'आधिकारिक दस्तावेज़ लोड हो रहे हैं',
        documentsLoadingBody: 'अधिकृत निर्णय दस्तावेज़ जांचे जा रहे हैं।',
        noDocumentsBody: 'इस निर्णय रिकॉर्ड के साथ कोई आधिकारिक दस्तावेज़ संलग्न नहीं है।',
        viewDocumentBtn: 'जांचें',
        downloadDocumentBtn: 'अधिकृत फ़ाइल खोलें',
        documentModalTitle: 'आधिकारिक निर्णय दस्तावेज़',
        officialDocumentBadge: 'आधिकारिक दस्तावेज़ (केवल-पठनीय)',
        documentIdLabel: 'दस्तावेज़ आईडी',
        signatureMetaLabel: 'हस्ताक्षर मेटाडेटा',
        documentReadOnlyNote: 'आधिकारिक दस्तावेज़ संबंधित प्राधिकारी द्वारा जारी केवल-पठनीय रिकॉर्ड हैं।',
        decisionHistoryHeading: 'निर्णय इतिहास',
        noHistoryBody: 'कोई पूर्व निर्णय संस्करण दर्ज नहीं है।',
        viewingDecisionBtn: 'देख रहे हैं',
        inspectDecisionBtn: 'संस्करण जांचें',
        followUpRecordsHeading: 'दर्ज अनुवर्ती कार्रवाइयां',
        appealRecordPrefix: 'अपील',
        reopeningRecordPrefix: 'पुनः खोलने का अनुरोध',
        feedbackRecordPrefix: 'नागरिक प्रतिक्रिया',
        noFeedbackHistoryBody: 'इस निर्णय के लिए कोई नागरिक प्रतिक्रिया दर्ज नहीं है।',
        noAppealsBody: 'इस शिकायत के लिए कोई अपील दर्ज नहीं है।',
        noReopeningsBody: 'इस शिकायत के लिए कोई पुनः खोलने का अनुरोध दर्ज नहीं है।',
        feedbackUnavailableNote: 'प्रतिक्रिया रिकॉर्ड अभी अनुपलब्ध हैं।',
        appealUnavailableNote: 'अपील इतिहास अभी अनुपलब्ध है।',
        reopeningUnavailableNote: 'पुनः खोलने का इतिहास अभी अनुपलब्ध है।',
        nextStepsHeading: 'आपके अगले कदम',
        nextStepsSubtitle: 'नीचे केवल वे विकल्प दिखाए गए हैं जो इस रिकॉर्ड के लिए वर्तमान में अनुमत हैं।',
        historicalActionsDisabledNote:
          'उपलब्ध अनुवर्ती कार्रवाइयां देखने के लिए वर्तमान निर्णय संस्करण पर लौटें।',
        noAuthorizedNextStepsNote: 'इस दृश्य में वर्तमान में कोई अतिरिक्त अनुवर्ती कार्रवाई अनुमत नहीं है।',
        continuedAssistanceNote: 'सामान्य मार्गदर्शन और सुरक्षा जानकारी स्वतंत्र रूप से उपलब्ध है।',
        openHelpBtn: 'सहायता व समर्थन',
        stepSupplementalInfo: 'अतिरिक्त जानकारी दें',
        stepAcknowledge: 'प्राप्ति स्वीकार करें',
        stepClarification: 'स्पष्टीकरण मांगें',
        stepAppeal: 'अपील दर्ज करें',
        stepReopening: 'केस फिर से खोलने का अनुरोध करें',
        stepFeedback: 'प्रतिक्रिया दें',
        stepViewDocuments: 'आधिकारिक दस्तावेज़ देखें',
        stepViewFollowups: 'अनुवर्ती रिकॉर्ड देखें',
        feedbackModalTitle: 'इस निर्णय पर प्रतिक्रिया दें',
        clarificationModalTitle: 'स्पष्टीकरण का अनुरोध करें',
        acknowledgementModalTitle: 'आधिकारिक निर्णय की प्राप्ति स्वीकार करें',
        appealModalTitle: 'अपील दर्ज करें',
        reopeningModalTitle: 'केस पुनः खोलने का अनुरोध करें',
        feedbackDisclosure:
          'प्रतिक्रिया देने से आपका अनुभव साझा होता है; यह अपने-आप निर्णय की स्वीकृति, अधिकारों का त्याग या अपील नहीं है।',
        clarificationDisclosure:
          'स्पष्टीकरण अनुरोध से विभाग से निर्णय की व्याख्या मांगी जाती है; यह अपील नहीं है और केस को फिर से नहीं खोलता।',
        acknowledgementDisclosure:
          'प्राप्ति स्वीकार करने से केवल सूचना प्राप्त होने की पुष्टि होती है; इससे आपके समीक्षा या अपील अधिकार समाप्त नहीं होते।',
        appealDisclosure:
          'अपील दर्ज करना आधिकारिक नीति नियमों के अधीन एक औपचारिक समीक्षा अनुरोध है और निर्णय बदलने की गारंटी नहीं देता।',
        reopeningDisclosure:
          'पुनः खोलने का अनुरोध प्राधिकारी से पुनर्विचार का आग्रह करता है; इससे शिकायत अपने-आप पुनः नहीं खुलती।',
        targetDecisionLabel: 'लक्षित निर्णय',
        actionUnavailableNote:
          'यह अनुवर्ती कार्रवाई इस निर्णय के लिए अभी अनुपलब्ध या अनुमत नहीं है।',
        decisionConflictNotice:
          'आपके तैयार करते समय आधिकारिक निर्णय अपडेट हो गया। कृपया सबमिट करने से पहले वर्तमान निर्णय जांच कर पुनः पुष्टि करें।',
        actionUncertainTitle: 'सबमिशन की स्थिति की पुष्टि नहीं हो सकी',
        actionUncertainBody:
          'संभव है आपका अनुरोध सर्वर तक पहुँच गया हो। दोहरी प्रविष्टि भेजने के बजाय स्थिति जांचें।',
        reconcileActionBtn: 'स्थिति जांचें',
        appealTextLabel: 'नागरिक द्वारा लिखित अपील का आधार',
        reopeningTextLabel: 'नागरिक द्वारा लिखित पुनः खोलने का कारण',
        clarificationTextLabel: 'आवश्यक प्रश्न या स्पष्टीकरण',
        acknowledgementNoteLabel: 'वैकल्पिक प्राप्ति टिप्पणी',
        feedbackTextLabel: 'आपकी प्रतिक्रिया (वैकल्पिक विवरण)',
        actionTextPlaceholder: 'सादे पाठ में स्पष्ट रूप से लिखें...',
        stagedAttachmentsLabel: 'स्थानीय सहायक फ़ाइलें (अपलोड नहीं हुईं)',
        stagedLocalBadge: 'मेमोरी में रखी',
        attachSupportingBtn: 'सहायक फ़ाइल संलग्न करें',
        defaultConfirmationLabel:
          'मैंने अपने कथन की समीक्षा कर ली है और इस अनुवर्ती अनुरोध को सबमिट करने की पुष्टि करता/करती हूँ।',
        snapshotConfirmedNote: 'पुष्टि स्नैपशॉट मेमोरी में लॉक किया गया',
        closeBtn: 'बंद करें',
        submittingActionBtn: 'सबमिट हो रहा है…',
        submitActionBtn: 'सबमिट करें',
        actionAcknowledgedNote: 'आपकी अनुवर्ती कार्रवाई की प्राप्ति स्वीकार हो गई है।',
        dismissOutcomeBtn: 'बंद करें',
        leaveUnresolvedTitle: 'असहेजे ड्राफ्ट या अनसुलझी कार्रवाई के साथ केस छोड़ें?',
        leaveUnresolvedBody:
          'टैब की मेमोरी में आपका असहेजा अनुवर्ती ड्राफ्ट या अनिश्चित सबमिशन जांच मौजूद है। केस छोड़ने पर यह हट जाएगा।',
        leaveUnresolvedConfirm: 'केस छोड़ें',
        leaveUnresolvedCancel: 'केस पर रहें',
      },
    },
    notifications: {
      eyebrow: 'जानकारी में रहें',
      refreshBtn: 'रीफ़्रेश करें',
      refreshingBtn: 'रीफ़्रेश हो रहा है…',
      preferencesBtn: 'प्राथमिकताएं',
      loadingTitle: 'अपडेट्स जांचे जा रहे हैं',
      loadingBody: 'CIPHER से अधिकृत सूचनाएं प्राप्त की जा रही हैं।',
      errorTitle: 'अपडेट्स प्राप्त नहीं किए जा सके',
      retryBtn: 'पुनः प्रयास करें',
      emptyTitle: 'आप पूरी तरह अद्यतन हैं।',
      emptyBody: 'आपके वर्तमान अधिकृत दायरे में कोई नया अपडेट नहीं है।',
      staleNotice: 'पिछले लोड किए गए अपडेट्स दिखाए जा रहे हैं; ताज़ा रीफ़्रेश विफल रहा।',
      filtersAriaLabel: 'अपडेट्स फ़िल्टर करें',
      filterAll: 'सभी अपडेट्स',
      filterActionRequired: 'कार्रवाई आवश्यक',
      filterUnread: 'अपठित',
      localFilterScopeNote: 'फ़िल्टर केवल इस दृश्य में वर्तमान में लोड किए गए अपडेट्स पर लागू होते हैं।',
      emptyFilterTitle: 'लोड की गई सूची में कोई मिलान नहीं',
      emptyFilterBody: 'लोड किए गए रिकॉर्ड में इस फ़िल्टर से कोई अपडेट मेल नहीं खाता।',
      clearFilterBtn: 'सभी अपडेट्स दिखाएं',
      unreadBadge: 'अपठित',
      readBadge: 'पठित',
      actionRequiredBadge: 'कार्रवाई आवश्यक',
      urgentBadge: 'तत्काल',
      deadlineLabel: 'अंतिम तिथि',
      inspectBtn: 'जांचें',
      markReadBtn: 'पठित मानें',
      markUnreadBtn: 'अपठित मानें',
      updatingReadBtn: 'अपडेट हो रहा है…',
      readMutationUncertain: 'सर्वर पर पठित स्थिति बदली या नहीं, इसकी पुष्टि नहीं हो सकी।',
      reconcileReadBtn: 'स्थिति जांचें',
      loadMoreBtn: 'अधिक लोड करें',
      loadingMoreBtn: 'लोड हो रहा है…',
      supportingGuidance:
        'अपडेट्स आपकी पंजीकृत शिकायतों में हुए बदलाव बताते हैं। किसी सूचना को पढ़ना आधिकारिक शिकायत रिकॉर्ड खोलने या औपचारिक उत्तर भेजने का विकल्प नहीं है।',
      detailModalTitle: 'सूचना विवरण',
      timestampLabel: 'दर्ज समय',
      sourceAuthorityLabel: 'स्रोत',
      caseReferenceLabel: 'शिकायत संदर्भ',
      actionRequiredDisclosure:
        'यह सूचना दर्शाती है कि शिकायत कार्यक्षेत्र में कार्रवाई आवश्यक है।',
      navPreferencesBtn: 'प्राथमिकताएं खोलें',
      navHelpBtn: 'सहायता व समर्थन',
      navCaseOverviewBtn: 'केस खोलें',
      navCaseJourneyBtn: 'यात्रा देखें',
      navCaseEvidenceBtn: 'प्रमाण देखें',
      navCaseCommunicationBtn: 'संवाद खोलें',
      navCaseResolutionBtn: 'निर्णय देखें',
      categories: {
        registration: 'पंजीकरण',
        case_development: 'केस प्रगति',
        departmental_communication: 'विभागीय संवाद',
        information_request: 'जानकारी अनुरोध',
        evidence_update: 'प्रमाण अपडेट',
        resolution_decision: 'निर्णय आदेश',
        decision_amendment: 'निर्णय संशोधन',
        appeal_update: 'अपील अपडेट',
        reopening_update: 'पुनः खोलने का अपडेट',
        administrative: 'प्रशासनिक सूचना',
        other: 'अपडेट',
      },
    },
    preferences: {
      sessionCheckingTitle: 'सत्र स्थिति जांची जा रही है',
      sessionCheckingBody: 'नागरिक प्रमाणीकरण और प्रोफ़ाइल उपलब्धता सत्यापित की जा रही है।',
      sessionUnavailableTitle: 'सत्र व प्रोफ़ाइल जानकारी अनुपलब्ध है',
      sessionUnavailableBody:
        'इस बिल्ड में प्रमाणीकरण और प्रोफ़ाइल सेवाएं कनेक्ट नहीं हैं। कोई कृत्रिम पहचान या खाता विवरण नहीं दिखाया जाता है।',
      sessionErrorTitle: 'सत्र सत्यापित नहीं हो सका',
      authenticatedCitizenFallback: 'प्रमाणीकृत नागरिक',
      sessionIdPrefix: 'सत्र आईडी',
      displayLanguageHeading: 'प्रदर्शन भाषा प्राथमिकता',
      displayLanguageNote:
        'आपके द्वारा लिखे गए कथनों में बदलाव किए बिना इंटरफ़ेस लेबल तुरंत अंग्रेज़ी, हिंदी और मराठी में बदल जाते हैं।',
      legacyStorageHeading: 'पुराना प्रोटोटाइप ब्राउज़र संग्रहण',
      legacyStorageDesc:
        'इस डिवाइस पर पुराना प्रोटोटाइप डेटा (cipher_portal_state_v1) मौजूद है। वर्तमान पोर्टल इसे अनदेखा करता है और आप इसे हटा सकते हैं।',
      clearLegacyBtn: 'पुराना नागरिक डेटा साफ़ करें',
      legacyClearedNote:
        'पुराना प्रोटोटाइप ब्राउज़र डेटा (cipher_portal_state_v1) साफ़ कर दिया गया है।',
      eyebrow: 'संवाद नियंत्रण',
      heading: 'संवाद प्राथमिकताएं',
      subtitle: 'जहाँ समर्थित हो, चुनें कि CIPHER आपको कैसे सूचित करे।',
      loadingTitle: 'संवाद प्राथमिकताएं लोड हो रही हैं',
      loadingBody: 'अधिकृत माध्यम, सूचना श्रेणियां और सहमति सेटिंग्स जांची जा रही हैं।',
      errorTitle: 'प्राथमिकताएं लोड नहीं हो सकीं',
      retryBtn: 'पुनः प्रयास करें',
      unavailableTitle: 'संवाद प्राथमिकताएं अभी अनुपलब्ध हैं',
      unavailableBody:
        'बैकएंड प्राथमिकता सेवा कनेक्ट न होने के कारण माध्यम सत्यापन, प्राथमिकताएं और सहमति सेटिंग्स अक्षम हैं।',
      staleNotice: 'पिछली लोड की गई प्राथमिकताएं दिखाई जा रही हैं।',
      malformedResponse: 'सेवा से अमान्य प्राथमिकता डेटा प्राप्त हुआ।',
      channelsHeading: 'संवाद माध्यम',
      statusUnavailableBadge: 'अनुपलब्ध',
      channelInPortal: 'पोर्टल-स्तरीय अपडेट्स',
      channelEmail: 'ईमेल सूचनाएं',
      channelTelegram: 'Telegram अपडेट्स',
      channelWhatsApp: 'WhatsApp अपडेट्स',
      inPortalDesc: 'आधिकारिक रिकॉर्ड और अपडेट्स आपके CIPHER पोर्टल में उपलब्ध रहते हैं।',
      emailDesc: 'सत्यापित सूचना ईमेल और सहमति इस बिल्ड में कनेक्ट नहीं हैं।',
      telegramDesc: 'दायरा-आधारित Telegram लिंकिंग इनटेक से अलग है और अभी अनुपलब्ध है।',
      whatsappDesc: 'सत्यापित WhatsApp सूचना लिंकिंग और सहमति अभी अनुपलब्ध हैं।',
      removeChannelBtn: 'संयोजन हटाएं',
      removeChannelConfirmTitle: 'जुड़ा हुआ संवाद माध्यम हटाएं?',
      removeChannelConfirmBody:
        'यह माध्यम हटाने से इस गंतव्य पर भविष्य की सूचनाएं बंद हो जाएंगी। पुराने रिकॉर्ड प्रभावित नहीं होंगे।',
      categoriesHeading: 'अपडेट के प्रकार',
      mandatoryBadge: 'अनिवार्य',
      commLanguageHeading: 'सूचना भाषा प्राथमिकता',
      commLanguageNote:
        'यह आपकी इंटरफ़ेस प्रदर्शन भाषा से अलग है और समर्थित होने पर भविष्य के संदेशों पर लागू होती है।',
      consentHeading: 'सहमति व गोपनीयता प्रकटीकरण',
      grantConsentBtn: 'सहमति दें',
      withdrawConsentBtn: 'सहमति वापस लें',
      unsavedChangesLabel: 'आपके पास असहेजे प्राथमिकता बदलाव हैं।',
      discardBtn: 'बदलाव हटाएं',
      saveBtn: 'बदलाव सहेजें',
      savingBtn: 'सहेजा जा रहा है…',
      versionConflictNotice:
        'आपके संपादन के दौरान प्राथमिकताएं कहीं और अपडेट हो गईं। बदलाव करने से पहले नवीनतम सहेजी गई प्राथमिकताएं लोड करें।',
      reloadLatestBtn: 'नवीनतम लोड करें',
      saveUncertainBody: 'यह सत्यापित नहीं हो सका कि आपके बदलाव सहेजे गए या नहीं।',
      savedConfirmedNote: 'आपकी संवाद प्राथमिकताएं सहेजी गई हैं।',
    },
  },
  mr: {
    shell: {
      portalLabel: 'नागरिक पोर्टल',
      workspaceSectionLabel: 'कार्यक्षेत्र',
      newReport: 'नवीन तक्रार',
      expandSidebar: 'नेव्हिगेशन साइडबार उघडा',
      collapseSidebar: 'नेव्हिगेशन साइडबार लहान करा',
      openMenu: 'नेव्हिगेशन मेनू उघडा',
      closeMenu: 'नेव्हिगेशन मेनू बंद करा',
      homeNav: 'मुख्यपृष्ठ',
      grievancesNav: 'माझ्या तक्रारी',
      updatesNav: 'अपडेट्स',
      updatesUnavailableAria: 'अपडेट्स (थेट संख्या अनुपलब्ध)',
      conversationsHeading: 'संवाद',
      conversationsUnavailable: 'सेवा जोडेपर्यंत इतिहास अनुपलब्ध आहे.',
      helpNav: 'मदत व सहाय्य',
      accountNav: 'खाते',
      signOutNav: 'साइन आउट',
      signingOutNav: 'साइन आउट...',
      workspaceTitles: {
        conversation: 'तक्रार नोंदवा',
        grievances: 'माझ्या तक्रारी',
        caseDetail: 'नोंदवलेली तक्रार',
        updates: 'अपडेट्स',
        help: 'मदत व सहाय्य',
        profile: 'खाते',
        notFound: 'पृष्ठ सापडले नाही',
      },
      reviewDraftButton: 'मसुदा तपासा',
      draftActiveTag: 'स्थानिक मसुदा सक्रिय',
      selectLanguage: 'भाषा निवडा',
      returnToLandingAria: 'CIPHER — मुख्य सार्वजनिक पृष्ठावर जा',
      searchConversationsAria: 'संवाद शोधा',
      searchConversationsPlaceholder: 'संवाद शोधा',
      clearSearchAria: 'शोध पुसा',
      noMatchingConversations: 'जुळणारे कोणतेही संवाद नाहीत.',
      searchLimitNote: 'अलीकडील 50 संवादांमधून निकाल दर्शविले आहेत.',
      newConversationFallback: 'नवीन संवाद',
      noSavedDrafts: 'अद्याप कोणतेही जतन केलेले संवाद नाहीत.',
      deleteConversationAction: 'संवाद हटवा',
      conversationActionsAria: 'संवाद पर्याय',
      updatesNewAria: 'अपडेट्स (नवीन अपडेट्स प्राप्त झाले)',
      backToGrievances: 'माझ्या तक्रारी',
      dateGroups: {
        today: 'आज',
        yesterday: 'काल',
        previous7Days: 'मागील 7 दिवस',
        older: 'जुने',
        undated: 'पूर्वीचे',
      },
      draftStatus: {
        saving: 'जतन होत आहे',
        saved: 'जतन झाले',
        unsaved: 'ऑफलाइन — जतन न केलेले बदल',
        paused: 'थांबवले आहे',
        error: 'तुमचे बदल जतन करता आले नाहीत',
        checkingSubmission: 'तुमची नोंदणी तपासत आहे',
      },
    },
    welcome: {
      eyebrow: 'ऐकले जाण्याची शांत जागा',
      headline: 'प्रत्येक आवाज महत्त्वाचा आहे.',
      subtitle: 'काय घडले ते तुमच्या स्वतःच्या शब्दांत सांगा.',
      offlineNotice: 'ऑनलाइन सहाय्य सेवा सध्या अनुपलब्ध आहे · केवळ स्थानिक मसुदा',
      offlineCompact: 'स्थानिक मसुदा उपलब्ध · सादरीकरण सेवा अनुपलब्ध',
      howToReport: 'तक्रार कशी करावी',
      trackGrievance: 'तक्रार ट्रॅक करा',
      getAssistance: 'मदत मिळवा',
      reassurance: 'सादर करण्यापूर्वी तुम्ही तुमच्या अहवालाचे पुनरावलोकन करू शकता.',
      emergencyLabel: 'तातडीची मदत: 112 वर कॉल करा',
    },
    composer: {
      inputLabel: 'तुमची तक्रार तुमच्या शब्दांत लिहा',
      placeholder: 'तुमची समस्या तुमच्या शब्दांत लिहा...',
      localHint: 'ऑफलाइन मोड',
      connectedHint: 'पाठवण्यासाठी Enter · नवीन ओळीसाठी Shift+Enter',
      addAttachmentAria: 'फायली किंवा आवाज जोडा',
      voiceAria: 'आवाज रेकॉर्ड करा',
      sendLocalAria: 'निवेदन जोडा',
      sendOnlineAria: 'CIPHER कडे पाठवा',
      removeAttachmentAria: 'जोडलेली फाइल काढा',
      localChipStatus: 'जोडलेले',
      modeOnlineLabel: 'ऑनलाइन',
      modeOfflineLabel: 'ऑफलाइन',
      switchToOfflineAria: 'ऑनलाइन मोड सक्रिय आहे. ऑफलाइन मोडवर जाण्यासाठी क्लिक करा',
      switchToOnlineAria: 'ऑफलाइन मोड सक्रिय आहे. ऑनलाइन मोडवर जाण्यासाठी क्लिक करा',
      offlineModeUnavailableAria: 'ऑनलाइन मोड सक्रिय आहे. ऑफलाइन मोड सध्या अनुपलब्ध आहे',
      onlineModeUnavailableAria: 'ऑफलाइन मोड सक्रिय आहे. ऑनलाइन मोड सध्या अनुपलब्ध आहे',
    },
    conversation: {
      citizenBadgeLocal: 'मसुदा',
      citizenBadgeVoice: 'आवाज निवेदन',
      citizenStatementAria: 'तुमचे निवेदन',
      conversationLogAria: 'तक्रार संवाद',
      removedAttachmentLabel: 'काढले',
      msgSending: 'पाठवत आहे…',
      msgAcknowledged: 'स्वीकारले',
      msgProcessing: 'प्रक्रियेत',
      msgCompleted: 'पाठवले',
      msgFailed: 'पाठवता आले नाही',
      msgUncertain: 'स्थिती अनिश्चित',
      msgCancelled: 'रद्द',
      linkedFilesLabel: 'जोडलेले',
      offlineNoticeTitle: 'ऑनलाइन सहाय्य सध्या अनुपलब्ध आहे',
      offlineNoticeBody:
        'तुम्ही तुमचा अहवाल लिहिणे सुरू ठेवू शकता, फायली जोडू शकता किंवा तयार झाल्यावर पुनरावलोकन करू शकता.',
      openReviewAction: 'तुमचा अहवाल तपासा',
      scrollToLatest: 'नवीनतम भागावर जा',
      sessionNotice: '',
    },
    surfaces: {
      closeSurface: 'पॅनेल बंद करा',
      addFilesAction: 'कागदपत्रे जोडा',
      addFilesDesc: 'PDF, Word, व्हिडिओ, ऑडिओ किंवा मजकूर (५० MiB पर्यंत)',
      addImagesAction: 'छायाचित्रे जोडा',
      addImagesDesc: 'डिव्हाइसवरून JPG, PNG, WEBP किंवा GIF प्रतिमा',
      recordVoiceAction: 'तुमचा आवाज रेकॉर्ड करा',
      recordVoiceDesc: 'बोलून तुमचे निवेदन नोंदवा आणि मजकूर तपासा',
      voiceEyebrow: 'आवाज निवेदन',
      voiceTitle: 'मोकळेपणाने बोला.',
      voiceRequesting: 'मायक्रोफोन परवानगीची विनंती…',
      voicePaused: 'रेकॉर्डिंग थांबवले आहे',
      voiceFinalizing: 'रेकॉर्डिंग तयार होत आहे…',
      voiceListenHeading: 'तुमचे निवेदन ऐका.',
      voiceEditInvalidatedNote:
        'लिखित निवेदनात बदल केल्यास संभाषणात जोडण्यापूर्वी खाली पुन्हा संमती देणे आवश्यक आहे.',
      voiceUnavailableNote:
        'ऑडिओ तुमच्या डिव्हाइसवर राहतो. स्वयंचलित मजकूर रूपांतरण सेवा सध्या अनुपलब्ध आहे.',
      evidenceEyebrow: 'पूरक माहिती',
      evidenceTitle: 'जोडलेल्या फायली',
      evidenceSubtitle: 'तुमच्या अहवालाशी संबंधित फायली जोडा आणि व्यवस्थापित करा.',
      evidenceUnavailableNote:
        'ऑनलाइन अपलोड सध्या अनुपलब्ध आहे. निवडलेल्या फायली या मसुद्यासोबत जोडलेल्या राहतील.',
      reviewEyebrow: 'पुनरावलोकन',
      reviewTitle: 'तुमचा अहवाल तपासा',
      doneStaging: 'पूर्ण',
      processingModeHeading: 'प्रोसेसिंग मोड',
      onlineModeLabel: 'ऑनलाइन मोड',
      onlineModeDesc: 'मानक क्लाउड सहाय्य',
      offlineModeLabel: 'ऑफलाइन मोड',
      offlineModeDesc: 'खाजगी स्थानिक सहाय्य',
    },
    dialogs: {
      leaveTitle: 'पोर्टल सोडायचे आणि मसुदा काढायचा का?',
      leaveBody:
        'तुमचा मसुदा केवळ या टॅबच्या मेमरीत आहे. मुख्य पृष्ठावर परत गेल्यास लिहिलेला मजकूर, स्थानिक फायली आणि सक्रिय रेकॉर्डिंग काढून टाकली जाईल.',
      leaveConfirm: 'काढा आणि बाहेर पडा',
      leaveCancel: 'येथेच थांबा',
      newReportTitle: 'नवीन तक्रार सुरू करायची आणि सध्याचा मसुदा काढायचा का?',
      newReportBody:
        'तुमचा सध्याचा मसुदा केवळ या टॅबच्या मेमरीत आहे. नवीन तक्रार सुरू केल्यास सध्याचा मजकूर आणि स्थानिक फायली निघून जातील.',
      newReportConfirm: 'नवीन तक्रार सुरू करा',
      newReportCancel: 'सध्याचा मसुदा ठेवा',
      signOutTitle: 'साइन आउट करायचे का?',
      signOutBody:
        'तुमच्याकडे जतन न केलेले बदल आहेत. साइन आउट केल्यास जतन न केलेली माहिती निघून जाऊ शकते.',
      signOutConfirm: 'साइन आउट',
      signOutCancel: 'रद्द करा',
      signOutError: 'सध्या साइन आउट करता आले नाही. कृपया पुन्हा प्रयत्न करा.',
    },
    pages: {
      grievancesTitle: 'माझ्या तक्रारी',
      grievancesSubtitle: 'CIPHER सेवांकडून प्राप्त झालेले अधिकृत तक्रार तपशील आणि स्थिती.',
      grievancesUnavailableTitle: 'तक्रार इतिहास सध्या अनुपलब्ध आहे',
      grievancesUnavailableBody:
        'बॅकएंड सेवा जोडल्यानंतर तुमच्या नोंदवलेल्या तक्रारी येथे दिसतील. कोणताही काल्पनिक तपशील दाखवला जात नाही.',
      updatesTitle: 'अपडेट्स',
      updatesSubtitle: 'CIPHER कडून अधिकृत तक्रार स्थिती अद्यतने आणि माहिती विनंत्या.',
      updatesUnavailableTitle: 'सूचना सेवा सध्या अनुपलब्ध आहे',
      updatesUnavailableBody:
        'बॅकएंड सूचना सेवा जोडल्यानंतर तुमचे अपडेट्स आणि न वाचलेली संख्या येथे दिसेल.',
      helpTitle: 'मदतीसाठी आम्ही येथे आहोत.',
      helpSubtitle: 'तक्रार प्रक्रिया, स्थानिक मसुदा गोपनीयता आणि तुमचे नियंत्रण समजून घ्या.',
      helpEmergencyTitle: 'भारतातील तातडीची आपत्कालीन मदत: 112 डायल करा',
      helpEmergencyBody:
        'जर घटना सध्या सुरू असेल, कोणी जखमी असेल किंवा तुम्ही प्रत्यक्ष धोक्यात असाल, तर ऑनलाइन अहवाल लिहिण्याऐवजी तात्काळ भारताच्या आपत्कालीन प्रतिसाद सेवेशी (112) संपर्क साधा.',
      helpDialLabel: '112 डायल करा',
      helpFaqHeading: 'वारंवार विचारले जाणारे प्रश्न',
      helpFaqs: [
        {
          q: 'तक्रार नोंदवण्यासाठी मला कायद्याची कलमे (BNS / IPC) माहीत असणे आवश्यक आहे का?',
          a: 'नाही. काय घडले ते टाइप करून किंवा आवाज रेकॉर्ड करून तुमच्या शब्दांत सांगा. वर्गीकरण व विभाग निश्चिती बॅकएंड प्रणाली आणि अधिकारी तपासणीवर अवलंबून असते.',
        },
        {
          q: 'CIPHER माझ्या संमतीशिवाय AI द्वारे तक्रार सादर करते का?',
          a: 'नाही. असत्यापित सूचना नागरिकांनी तपासलेल्या माहितीपेक्षा वेगळ्या ठेवल्या जातात आणि सादर करण्यापूर्वी तुमची स्पष्ट संमती आवश्यक असते.',
        },
        {
          q: 'CIPHER वर तक्रार नोंदवणे म्हणजे आपोआप FIR होते का?',
          a: 'नाही. CIPHER वरील नोंदणी ही डिजिटल तक्रार नोंद असते आणि ती स्वतःहून अधिकृत FIR ठरत नाही.',
        },
        {
          q: 'सध्या माझा मसुदा आणि निवडलेल्या फायली कुठे ठेवल्या जातात?',
          a: 'बॅकएंड सेवा जोडेपर्यंत मसुदा आणि निवडलेल्या फायली केवळ या टॅबच्या मेमरीत राहतात (रीफ्रेश केल्यास जतन राहत नाहीत) आणि सर्व्हरवर पाठवल्या जात नाहीत.',
        },
      ],
      accountTitle: 'खाते आणि प्राधान्ये',
      accountSubtitle: 'तुमची भाषा पसंती व्यवस्थापित करा आणि सद्य सत्र स्थिती पहा.',
      notFoundTitle: 'पृष्ठ उपलब्ध नाही',
      returnHome: 'कार्यक्षेत्रावर परत जा',
    },
    review: {
      docEyebrow: 'नागरिक दस्तऐवज तपासणी',
      localDraftIdLabel: 'स्थानिक मसुदा आयडी',
      unavailableTitle: 'अधिकृत सादरीकरण आणि बॅकएंड तपासणी सध्या अनुपलब्ध आहे',
      unavailableBody:
        'तुम्ही तुमची नोंदवलेली माहिती तपासू शकता आणि अनोंदणीकृत मसुद्याचा सारांश जतन करू शकता. अधिकृत तक्रार नोंदणीसाठी सत्यापित बॅकएंड सेवा आवश्यक आहे.',
      submissionPreventedTitle: 'सादरीकरण थांबवले — नोंदणी सेवा अनुपलब्ध आहे',
      submissionUncertainTitle: 'सादरीकरणाची स्थिती अनिश्चित आहे',
      registrationFailedTitle: 'नोंदणी अयशस्वी झाली',
      correlationIdLabel: 'सहसंबंध आयडी',
      section1Eyebrow: '01 · तुमची तक्रार',
      section1Title: 'नागरिकाने लिहिलेला घटनेचा सारांश',
      editSummary: 'सारांश बदला',
      incidentDescriptionLabel: 'घटनेचे वर्णन',
      cancel: 'रद्द करा',
      saveSummary: 'सारांश जतन करा',
      noDescriptionYet: 'अद्याप कोणतेही वर्णन लिहिलेले नाही.',
      section2Eyebrow: '02 · तुमची मूळ निवेदने',
      section2Title: 'नागरिकाची मूळ निवेदने',
      markStatementsReviewed: 'सर्व निवेदने तपासलेली माना',
      unreviewedNoticeSingular: 'वरील सारांशाव्यतिरिक्त 1 अतिरिक्त नागरिक निवेदन जोडले आहे.',
      unreviewedNoticePlural: 'अतिरिक्त नागरिक निवेदने वरील सारांशाव्यतिरिक्त जोडली आहेत.',
      noStatementsYet: 'अद्याप कोणतेही क्रमिक निवेदन नोंदवलेले नाही.',
      statementPrefix: 'निवेदन',
      reviewedVoiceTag: 'तपासलेला आवाज',
      appendAction: 'जोडा',
      includedReviewedBadge: 'सारांशात समाविष्ट',
      additionalBadge: 'अतिरिक्त',
      section3Eyebrow: '03 · पूरक माहिती',
      section3Title: 'स्थानिक पातळीवर निवडलेल्या फायली',
      manageFiles: 'फायली व्यवस्थापित करा',
      noFilesSelected: 'कोणतीही फाइल निवडलेली नाही.',
      localOnlyBadge: 'केवळ स्थानिक',
      section4Eyebrow: '04 · तपासणी आणि संमती',
      smsUpdates: 'SMS अद्यतने',
      whatsappUpdates: 'WhatsApp अद्यतने',
      emailUpdates: 'ईमेल अद्यतने',
      classificationLabel: 'वर्गीकरण आणि विभाग निश्चिती:',
      classificationUnavailable: 'बॅकएंड तपासणी जोडेपर्यंत अनुपलब्ध.',
      firNotice:
        'CIPHER वर तक्रार सादर करणे म्हणजे आपोआप अधिकृत प्रथम माहिती अहवाल (FIR) ठरत नाही.',
      confirmCheckboxDesc:
        'नोंदणीचा प्रयत्न करण्यापूर्वी नागरिकाची स्पष्ट संमती आवश्यक आहे.',
      confirmValidationHint: 'कृपया आधी वरील संमती चौकटीत तपासून खूण करा.',
      confirmationInvalidatedNotice:
        'मागील संमतीनंतर तुमचा तक्रार तपशील किंवा फायली बदलल्या आहेत. कृपया पुन्हा तपासून संमती द्या.',
      exportLocalDraft: 'स्थानिक मसुदा जतन करा (.txt)',
      exportedLocalDraft: 'जतन केले (.txt)',
      discardDraft: 'मसुदा काढून टाका',
      submissionUnavailableBtn: 'सादरीकरण अनुपलब्ध (बॅकएंड नाही)',
      registeredBadge: 'नोंदवलेले',
      statusLabel: 'स्थिती',
      departmentLabel: 'विभाग',
      pendingAssignment: 'वाटप प्रलंबित',
      closeBtn: 'बंद करा',
      discardDialogTitle: 'हा जतन न केलेला मसुदा काढून टाकायचा?',
      discardDialogBody:
        'तुमचा मसुदा केवळ या टॅबच्या मेमरीत आहे. काढून टाकल्यास तुमची निवेदने, स्थानिक फायली आणि सक्रिय रेकॉर्डिंग कायमचे निघून जाईल.',
      discardDialogConfirm: 'मसुदा काढून टाका',
      discardDialogCancel: 'मसुदा ठेवा',
      formalReviewEyebrow: 'औपचारिक तपासणी',
      formalReviewTitle: 'तुमची तक्रार तपासा',
      formalReviewSubtitle:
        'संमती देण्यापूर्वी तुम्ही नोंदवलेला अहवाल तुमच्या अपेक्षेप्रमाणे अचूक आहे का ते तपासा.',
      statusReviewedLocally: 'स्थानिक पातळीवर तपासलेले',
      statusChangesRequireReview: 'बदलांची तपासणी आवश्यक',
      statusLocalDraft: 'स्थानिक मसुदा',
      statusRegistrationUnavailable: 'अधिकृत सादरीकरण अनुपलब्ध',
      section4ContactEyebrow: '04 · संपर्क आणि सूचना प्राधान्ये',
      section4ContactTitle: 'ऐच्छिक नागरिक सूचना माध्यमे',
      contactChannelUnverifiedNote:
        'बॅकएंड संपर्क पडताळणी जोडेपर्यंत या माध्यमांची पडताळणी अपूर्ण राहते.',
      contactNoneSelected: 'या मसुद्यात कोणतेही सूचना माध्यम निवडलेले नाही.',
      section5Eyebrow: '05 · तपासणी आवश्यकता व प्रकटीकरण',
      section5Title: 'स्थानिक तयारी व प्रणाली मर्यादा',
      reqLocalHeading: 'स्थानिक आवश्यकता',
      reqBackendHeading: 'बॅकएंड-आधारित आवश्यकता (अनुपलब्ध)',
      reqInfoHeading: 'माहितीपूर्ण सूचना',
      reqMissingNarrative: 'संमती देण्यापूर्वी तक्रार वर्णन लिहा किंवा समाविष्ट करा.',
      reqBackendUnavailable:
        'तुम्ही तुमच्या अहवालाची स्थानिक तपासणी करू शकता. अधिकृत नोंदणी आणि स्वयंचलित पडताळणी सध्या अनुपलब्ध आहेत.',
      reqTabMemoryDisclosure:
        'हा मसुदा केवळ या टॅबच्या मेमरीत ठेवला आहे; पृष्ठ रिफ्रेश किंवा बंद केल्यास तो जाऊ शकतो.',
      reqLocalReviewNotSubmission:
        'स्थानिक तपासणी संमती केवळ या मसुद्यातील तुमचा हेतू नोंदवते; ती तक्रार नोंदणी ठरत नाही.',
      section6Eyebrow: '06 · स्पष्ट नागरिक संमती',
      section6Title: 'अहवालाची अचूकता निश्चित करा',
      confirmationCheckboxLabel:
        'मी या अहवालातील माहिती तपासली आहे आणि मी तीच सादर करू इच्छितो याची पुष्टी करतो/करते.',
      reviewedLocallyStatus: 'स्थानिक पातळीवर तपासलेले (सुधारणा',
      confirmLocalReviewHint: 'स्थानिक तपासणी पूर्ण झाली. अधिकृत सादरीकरण सध्या अनुपलब्ध आहे.',
      viewInConversationAction: 'संवादात पहा',
      localFileNotUploaded: 'स्थानिक फाइल — अपलोड केलेली नाही',
      narrativeConflictNotice:
        'तुम्ही संपादित करत असताना मूळ सारांश बदलला आहे. पुढे कसे जायचे ते निवडा:',
      narrativeConflictKeep: 'माझे बदल ठेवा',
      narrativeConflictLoadLatest: 'नवीनतम लोड करा',
      submittingTitle: 'तुमची तक्रार सादर केली जात आहे',
      submittingBody: 'नोंदणी विनंती पूर्ण होईपर्यंत कृपया प्रतीक्षा करा.',
      uncertainTitle: 'नोंदणीची स्थिती निश्चित होऊ शकली नाही.',
      uncertainBody:
        'तुमची विनंती कदाचित पोहोचली असेल. स्थिती तपासल्याशिवाय पुन्हा सादर केल्यास दुहेरी तक्रार नोंदवली जाऊ शकते.',
      reconcilingTitle: 'नोंदणी स्थिती तपासत आहे',
      reconciliationUnavailableNote: 'अधिकृत स्थिती पडताळणी सेवा सध्या अनुपलब्ध आहे.',
      reconcileAction: 'नोंदणी स्थिती तपासा',
      receiptEyebrow: 'नोंदणी पावती',
      receiptHeading: 'तुमची तक्रार नोंदवली गेली आहे',
      receiptSubtitle:
        'भविष्यातील संवादासाठी आणि स्थिती अद्यतनांसाठी तुमचा तक्रार संदर्भ जपून ठेवा.',
      referenceLabel: 'अधिकृत तक्रार संदर्भ',
      copyRefBtn: 'संदर्भ कॉपी करा',
      copiedRefBtn: 'कॉपी झाले',
      copyRefFailed: 'क्लिपबोर्ड वापरता आला नाही. कृपया संदर्भ स्वतः कॉपी करा.',
      registeredAtLabel: 'नोंदणी वेळ',
      startNewReportBtn: 'नवीन तक्रार सुरू करा',
      receiptNonFirNote:
        'नोंदणीमुळे अधिकृत CIPHER तक्रार नोंद तयार होते. ती स्वतःहून वैधानिक FIR किंवा कायदेशीर निर्णय ठरत नाही.',
      receiptSealNote:
        'हे संस्थात्मक चिन्ह प्रमाणित प्रणाली नोंदणी नोंदीची पावती दर्शवते.',
      viewGrievanceBtn: 'तक्रार पहा',
      viewGrievanceUnavailableNote:
        'थेट केस कार्यक्षेत्र सेवा सध्या अनुपलब्ध आहे. तुमचा अधिकृत संदर्भ वरीलप्रमाणे जतन केलेला आहे.',
    },
    evidence: {
      replaceFileAria: 'पूरक फाइल बदला',
      dismiss: 'बंद करा',
      selectFilesAria: 'पूरक फायली निवडा',
      selectImagesPrompt: 'तुमच्या डिव्हाइसवरून प्रतिमा निवडा (JPG, PNG, WEBP, GIF)',
      selectAllFilesPrompt: 'स्थानिक ठेवायच्या फायली तुमच्या डिव्हाइसवरून निवडा',
      limitAndRejectedHint: 'प्रति फाइल ५० MiB पर्यंत · SVG व एक्झिक्युटेबल फायली नाकारल्या जातात',
      chooseFiles: 'फायली निवडा',
      locallySelectedHeading: 'स्थानिक पातळीवर निवडलेल्या फायली',
      selectedLocallyMeta: 'स्थानिक निवड (अपलोड केलेली नाही)',
      localOnlyBadge: 'केवळ स्थानिक',
      linkedToStatementBadge: 'निवेदनासोबत जोडलेली',
      replaceFileTitle: 'फाइल बदला',
      removeFileTitle: 'फाइल काढा',
      fileDescAriaPrefix: 'फाइल वर्णन:',
      fileDescPlaceholder: 'या फाइलबाबत ऐच्छिक टीप...',
      emptyTitle: 'पूरक पुरावा',
      emptyBody: 'तुमची तक्रार स्पष्ट करण्यासाठी मदत करणाऱ्या फायली तुम्ही जोडू शकता.',
      metadataDateAdded: 'मसुद्यात जोडले',
      metadataLastModified: 'ब्राउझरने नोंदवलेला फाइल बदल दिनांक',
      metadataTypeLabel: 'नोंदवलेला प्रकार',
      metadataSizeLabel: 'फाइल आकार',
      localOnlyStatus: 'स्थानिक मसुद्यात उपलब्ध · अपलोड केलेले नाही',
      checksumLabel: 'स्थानिक SHA-256 चेकसम',
      checksumComputeBtn: 'स्थानिक SHA-256 मोजा',
      checksumComputing: 'मोजत आहे…',
      checksumTooLarge: 'मेमरी सुरक्षिततेसाठी स्थानिक SHA-256 गणना २५ MiB पर्यंतच्या फायलींपुरती मर्यादित आहे.',
      checksumUnsupported: 'या ब्राउझरमध्ये Web Crypto SHA-256 उपलब्ध नाही.',
      checksumNote:
        'चेकसम केवळ या फाइलच्या बाइट्सची ओळख पटवतो. तो पुराव्याची सत्यता किंवा मूळ सिद्ध करत नाही.',
      descLabel: 'हा पुरावा तुमच्या तक्रारीशी कसा संबंधित आहे?',
      descEditBtn: 'टीप बदला',
      descSaveBtn: 'जतन करा',
      descCancelBtn: 'रद्द करा',
      descEmpty: 'अद्याप कोणतेही नागरिक वर्णन जोडलेले नाही.',
      assocHeading: 'संबंधित नागरिक निवेदने आणि तक्रार',
      assocGrievanceLabel: 'तक्रार-स्तरीय पूरक पुरावा म्हणून समाविष्ट करा',
      assocStatementsEmpty: 'कथनाशी जोडण्यासाठी आधी संवादात निवेदन जोडा.',
      assocStatementPrefix: 'निवेदन',
      replacementHistoryHeading: 'स्थानिक बदलांचा इतिहास',
      replacementHistoryNote: 'या जतन न केलेल्या मसुद्यात केलेल्या स्थानिक फाइल बदलांची नोंद.',
      replacedFromPrefix: 'बदललेली फाइल:',
      removeConfirmTitle: 'ही पुरावा फाइल स्थानिक मसुद्यातून काढायची का?',
      removeConfirmBody:
        'यामुळे फाइल आणि तिचे स्थानिक संबंध काढले जातील. मागील तपासणी संमती पुन्हा तपासावी लागेल.',
      removeConfirmBtn: 'मसुद्यातून काढा',
      removeCancelBtn: 'फाइल ठेवा',
      inspectAriaPrefix: 'तपासा:',
      zoomInAria: 'प्रतिमा मोठी करा',
      zoomOutAria: 'प्रतिमा लहान करा',
      zoomResetAria: 'झूम रीसेट करा',
      fitViewLabel: 'बसवा',
      previewUnavailable: 'या फाइल प्रकारासाठी इनलाइन पूर्वावलोकन उपलब्ध नाही.',
      previewDecodeError: 'ही फाइल स्थानिक पातळीवर उघडता आली नाही. फाइल माहिती सुरक्षित आहे.',
      textPreviewTruncated: 'साध्या मजकुराचे पहिले 32 KiB दाखवले आहेत.',
      loadingTextPreview: 'मजकूर पूर्वावलोकन लोड होत आहे…',
    },
    voice: {
      languageLabel: 'भाषा',
      voiceLangGroupAria: 'आवाज निवेदन भाषा',
      startRecordingAria: 'आवाज रेकॉर्डिंग सुरू करा',
      stopRecordingAria: 'आवाज रेकॉर्डिंग थांबवा',
      resumeRecordingAria: 'आवाज रेकॉर्डिंग पुन्हा सुरू करा',
      startRecordingBtn: 'रेकॉर्डिंग सुरू करा',
      pauseBtn: 'थांबवा',
      resumeBtn: 'पुढे चालू ठेवा',
      stopAndReviewBtn: 'थांबवा व तपासा',
      discardBtn: 'काढून टाका',
      browserSpeechOptInLabel: 'ऐच्छिक ब्राउझर वाक्-ते-मजकूर मदत',
      browserSpeechOptInDesc:
        'तुमच्या ब्राउझरची SpeechRecognition API वापरते (ऑडिओ ब्राउझर प्रदात्याकडे जाऊ शकतो, CIPHER कडे नाही).',
      recordedAudioHeading: 'रेकॉर्ड केलेला ऑडिओ ऐका',
      noPlayableAudio: 'या प्रयत्नासाठी ऐकण्यायोग्य ऑडिओ उपलब्ध नाही.',
      writtenStatementLabel: 'लिखित निवेदन (बोललेले तपासा किंवा लिहा)',
      originBrowserSpeech: 'ब्राउझर वाक् मजकूर (असत्यापित)',
      originCitizenCorrected: 'नागरिकाने संपादित मजकूर (असत्यापित)',
      originManual: 'नागरिकाने लिहिलेले (असत्यापित)',
      originNotConfirmed: 'अद्याप संमती नाही',
      transcriptPlaceholder:
        'स्वयंचलित मदत वापरली नसल्यास किंवा मजकूर न आल्यास, तुमचे निवेदन येथे लिहा...',
      confirmedOnlyNote:
        'केवळ खाली तुम्ही तपासून संमती दिलेला मजकूरच तुमच्या स्थानिक संवादात जोडला जाईल.',
      existingDescriptionLegend: 'तुमच्या मसुद्यात आधीच घटनेचे वर्णन आहे',
      applyStatementOnly: 'वेगळे नागरिक निवेदन म्हणून जोडा',
      applyAppendBelow: 'सध्याच्या वर्णनाखाली जोडा',
      confirmCheckboxLabel:
        'मी हे लिखित निवेदन तपासले आहे आणि मला माझ्या मसुद्यात तेच जोडायचे आहे याची पुष्टी करतो/करते.',
      voiceInputLabel: 'व्हॉइस इनपुट',
      statusListening: 'ऐकत आहे',
      statusProcessing: 'लिप्यंतरण सुरू आहे…',
      statusCompleted: 'लिप्यंतरण तयार आहे',
      instructionListening: 'तुमच्या पसंतीच्या भाषेत नैसर्गिकपणे बोला.',
      instructionPaused: 'रेकॉर्डिंग थांबवले आहे. तयार झाल्यावर पुन्हा सुरू करा.',
      instructionProcessing: 'तुमचे बोलणे संपादन करण्यायोग्य निवेदनात रूपांतरित केले जात आहे.',
      instructionError: 'मायक्रोफोन परवानगी तपासा किंवा पुन्हा प्रयत्न करा.',
      discardConfirmTitle: 'व्हॉइस रेकॉर्डिंग काढून टाकायचे?',
      discardConfirmBody: 'तुमचे सध्याचे रेकॉर्डिंग हटवले जाईल आणि ते पुन्हा मिळवता येणार नाही.',
      discardConfirmAction: 'रेकॉर्डिंग काढा',
    },
    document: {
      accessButtonLabel: 'दस्तऐवज',
      accessButtonAriaOpen: 'जीवंत दस्तऐवज बंद करा',
      accessButtonAriaClosed: 'जीवंत दस्तऐवज उघडा',
      unseenUpdateLabel: 'दस्तऐवज अद्यतनित',
      eyebrow: 'जीवंत दस्तऐवज',
      title: 'तुमची तक्रार',
      notSubmittedNote: 'केवळ स्थानिक मसुदा · या टॅबच्या मेमरीत · अद्याप सादर केले नाही',
      closePanelAria: 'जीवंत दस्तऐवज पॅनेल बंद करा',
      statusLocalDraft: 'स्थानिक मसुदा',
      statusChangesRequireReview: 'बदलांची तपासणी आवश्यक',
      statusReviewedLocally: 'स्थानिक पातळीवर तपासलेले',
      sec1Eyebrow: '01 — तक्रारीचे कथन',
      sec1Title: 'नागरिक-नियंत्रित घटनेचे वर्णन',
      narrativeProvenanceEdited: 'तुम्ही संपादित केलेले · मूळ निवेदने खाली सुरक्षित आहेत',
      narrativeProvenanceFromStatements: 'तुमच्या निवेदनापासून सुरू · मूळ मजकूर खाली सुरक्षित आहे',
      narrativeEmpty: 'अद्याप कोणतेही तक्रार वर्णन जोडलेले नाही.',
      editBtn: 'संपादित करा',
      saveBtn: 'जतन करा',
      cancelBtn: 'रद्द करा',
      narrativeInputLabel: 'तक्रार वर्णनाचा मजकूर',
      conflictNotice:
        'तुम्ही संपादित करत असताना मूळ सारांश बदलला आहे. पुढे कसे जायचे ते निवडा:',
      conflictKeepMine: 'माझे बदल ठेवा',
      conflictLoadLatest: 'नवीनतम लोड करा',
      sec2Eyebrow: '02 — मूळ निवेदने',
      sec2Title: 'क्रमवार नागरिक मूळ नोंद',
      statementsEmpty: 'तुमची स्वीकारलेली निवेदने येथे दिसतील.',
      modalityWritten: 'लिखित निवेदन',
      modalityVoice: 'तपासलेले आवाज निवेदन',
      showMore: 'संपूर्ण मजकूर वाचा',
      showLess: 'कमी दाखवा',
      viewInConversation: 'संवादात पहा',
      appendToNarrative: 'वर्णनात समाविष्ट करा',
      incorporatedBadge: 'वर्णनात समाविष्ट',
      unreviewedBadge: 'तपासणी आवश्यक',
      removedFilesPrefix: 'मसुद्यातून काढलेल्या फायली:',
      sec3Eyebrow: '03 — पूरक पुरावा',
      sec3Title: 'स्थानिक पातळीवर ठेवलेल्या फायली',
      evidenceEmpty: 'कोणताही पूरक पुरावा जोडलेला नाही.',
      manageEvidenceBtn: 'फायली व्यवस्थापित करा',
      linkedToStatementPrefix: 'निवेदनासोबत जोडलेले',
      unassignedEvidence: 'मसुद्यात ठेवलेले (अद्याप निवेदनाशी जोडलेले नाही)',
      replacedPreviousPrefix: 'मागील स्थानिक फाइल बदलली:',
      localOnlyStatus: 'केवळ स्थानिक (अपलोड केलेले नाही)',
      sec4Eyebrow: '04 — तपासणी आवश्यकता',
      sec4Title: 'स्थानिक तपासणी यादी',
      reqMissingNarrative: 'सादरीकरण तपासणीपूर्वी तक्रारीचे वर्णन जोडा किंवा लिहा.',
      reqUnreviewedSingular: '1 अतिरिक्त नागरिक निवेदन तपासणे आवश्यक आहे.',
      reqUnreviewedPlural: 'अतिरिक्त नागरिक निवेदने तपासणे आवश्यक आहेत.',
      reqConfirmationInvalidated: 'संमतीनंतर दस्तऐवज बदलला — पुन्हा संमती आवश्यक आहे.',
      reqConfirmationNeeded: 'नोंदणीपूर्वी नागरिकाची स्पष्ट संमती आवश्यक आहे.',
      reqConfirmedLocally: 'सध्याच्या सुधारणेसाठी स्थानिक पातळीवर तपासलेले आणि संमत.',
      reqSubmissionUnavailable:
        'अधिकृत सादरीकरण आणि स्वयंचलित विश्लेषण अनुपलब्ध आहे (बॅकएंड जोडलेले नाही).',
      contactPrefsHeading: 'मसुद्यातील अद्यतन पसंती',
      openReviewBtn: 'तपासा व संमती द्या',
      exportDraftBtn: 'मसुदा जतन करा (.txt)',
      exportedDraftBtn: 'जतन केले (.txt)',
      announceAvailable: 'तुमचा जीवंत दस्तऐवज आता उपलब्ध आहे.',
      announceStatementAdded: 'तुमच्या जीवंत दस्तऐवजात नवीन नागरिक निवेदन जोडले गेले.',
      announceNarrativeUpdated: 'जीवंत दस्तऐवजातील तक्रार वर्णन अद्यतनित झाले.',
      announceEvidenceUpdated: 'जीवंत दस्तऐवजातील पूरक पुरावा अद्यतनित झाला.',
      announceReviewUpdated: 'दस्तऐवज तपासणी स्थिती अद्यतनित झाली.',
      overlayDialogTitle: 'जीवंत दस्तऐवज — तुमची तक्रार',
      returnToConversation: 'संवादावर परत जा',
    },
    cases: {
      states: {
        unauthenticatedTitle: 'प्रमाणीकरण आवश्यक आहे',
        forbiddenTitle: 'प्रवेश नाकारला',
      },
      library: {
        eyebrow: 'तक्रार संग्रह',
        loadingTitle: 'तक्रार नोंदी तपासत आहे',
        loadingBody: 'CIPHER कडून अधिकृत तक्रार इतिहास मागवला जात आहे.',
        errorTitle: 'तक्रारी मिळवता आल्या नाहीत',
        queryErrorBody: 'तक्रार नोंदी मिळवताना त्रुटी आली.',
        malformedResponse: 'सेवेकडून अवैध तक्रार यादी स्वरूप प्राप्त झाले.',
        emptyTitle: 'कोणतीही तक्रार सापडली नाही',
        emptyBody: 'तुमच्या सत्रासाठी कोणतीही नोंदवलेली तक्रार आढळली नाही.',
        staleNotice: 'पूर्वी लोड केलेल्या नोंदी दाखवल्या आहेत; ताजे रिफ्रेश पूर्ण झाले नाही.',
        searchPlaceholder: 'संदर्भ, स्थिती किंवा सारांशावरून लोड केलेल्या तक्रारी शोधा',
        sortLabel: 'क्रम',
        sortNewest: 'नवीनतम',
        sortOldest: 'सर्वात जुनी',
        localFilterScopeNote: 'शोध आणि क्रम केवळ या दृश्यात लोड केलेल्या नोंदींवर लागू होतात.',
        noFilterMatchesTitle: 'लोड केलेल्या यादीत जुळणारी तक्रार नाही',
        noFilterMatchesBody: 'लोड केलेल्या तक्रारी पाहण्यासाठी शोध मजकूर साफ करा किंवा बदला.',
        clearSearchBtn: 'फिल्टर साफ करा',
        openCaseAction: 'केस उघडा',
        loadMoreBtn: 'जुन्या तक्रारी लोड करा',
        loadingMoreBtn: 'लोड होत आहे…',
        localDraftBadge: 'नोंदणी नसलेला स्थानिक मसुदा (केवळ मेमरीत)',
        inspectDraftBtn: 'मसुदा पहा',
        localDraftNote: 'हा स्थानिक मसुदा अधिकृत तक्रार म्हणून नोंदलेला नाही. जोडलेल्या स्थानिक फायली:',
      },
      workspace: {
        eyebrow: 'तुमचे प्रकरण',
        backToLibrary: 'माझ्या तक्रारींवर परत जा',
        refreshBtn: 'रिफ्रेश करा',
        refreshingBtn: 'रिफ्रेश होत आहे…',
        retryBtn: 'पुन्हा प्रयत्न करा',
        untitledHeading: 'नोंदवलेली तक्रार नोंद',
        copyBtn: 'संदर्भ कॉपी करा',
        copiedBtn: 'कॉपी झाले',
        copyFailedNote: 'क्लिपबोर्ड वापरता आला नाही. कृपया संदर्भ स्वतः कॉपी करा.',
        registeredAtLabel: 'नोंदणी वेळ',
        departmentLabel: 'विभाग',
        departmentUndisclosed: 'अद्याप जाहीर नाही',
        categoryLabel: 'प्रकार',
        categoryUndisclosed: 'नमूद नाही',
        locationLabel: 'ठिकाण',
        loadingTitle: 'तक्रार नोंद लोड होत आहे',
        loadingBody: 'अधिकृत प्रकरण तपशील आणि जीवनचक्र स्थिती मिळवली जात आहे.',
        unavailableTitle: 'केस कार्यक्षेत्र सध्या अनुपलब्ध आहे',
        errorTitle: 'ही तक्रार लोड करता आली नाही',
        caseNotFoundTitle: 'तक्रार नोंद सापडली नाही',
        caseNotFoundBody: 'तुमच्या खात्यासाठी या संदर्भाशी जुळणारी अधिकृत तक्रार आढळली नाही.',
        malformedResponse: 'सेवेकडून मिळालेली प्रकरण नोंद अपूर्ण किंवा अवैध होती.',
        staleNotice: 'रिफ्रेश अयशस्वी झाल्यामुळे पूर्वी लोड केलेली प्रकरण माहिती दाखवली आहे.',
        invalidReferenceTitle: 'अवैध तक्रार संदर्भ',
        invalidReferenceBody: 'या URL मध्ये वैध अधिकृत तक्रार संदर्भ ओळखकर्ता नाही.',
        localDraftRouteTitle: 'स्थानिक मसुद्यासाठी केस कार्यक्षेत्र नसते',
        localDraftRouteBody:
          'हा ओळखकर्ता नोंदणी नसलेल्या स्थानिक ब्राउझर मसुद्याचा आहे. केवळ अधिकृतपणे नोंदलेल्या तक्रारी केस कार्यक्षेत्रात उघडतात.',
        sectionTabsAria: 'प्रकरण विभाग',
        tabOverview: 'सारांश',
        tabJourney: 'प्रवास',
        tabEvidence: 'पुरावा',
        tabCommunication: 'संवाद',
        tabResolution: 'निर्णय',
        narrativeEyebrow: 'नोंदवलेला दस्तऐवज',
        narrativeHeading: 'नोंदवलेले तक्रार वर्णन',
        readOnlyRecordBadge: 'अधिकृत केवळ-वाचनीय नोंद',
        nonFirDisclosure:
          'CIPHER वरील अधिकृत तक्रार नोंदणी म्हणजे आपोआप वैधानिक FIR किंवा कायदेशीर निर्णय ठरत नाही.',
        evidenceCountSuffix: 'नोंदवलेल्या पुरावा फायली या प्रकरणाशी जोडल्या आहेत.',
        seeEvidenceTabNote: 'नोंदवलेल्या पुराव्यांची स्थिती आणि तपशील पहा.',
        openEvidenceTabBtn: 'पुरावा पहा',
        commsCountSuffix: 'अधिकृत किंवा नागरिक संवाद नोंदी आहेत.',
        seeCommsTabNote: 'प्रकरण संदेश आणि विभागीय माहिती विनंत्या पहा.',
        openCommsTabBtn: 'संवाद पहा',
        lazyLoading: 'केस कार्यक्षेत्र लोड होत आहे…',
      },
      journey: {
        eyebrow: 'सुवर्ण प्रवास',
        heading: 'प्रकरण जीवनचक्र',
        subtitle: 'CIPHER ने अधिकृत क्रमाने नोंदवलेल्या वास्तविक प्रकरण घटना.',
        loadingTitle: 'प्रकरण प्रवास लोड होत आहे',
        loadingBody: 'निश्चित जीवनचक्र घटना मागवल्या जात आहेत.',
        unavailableTitle: 'प्रकरण प्रवास अनुपलब्ध आहे',
        errorTitle: 'प्रकरण प्रवास लोड करता आला नाही',
        emptyTitle: 'अद्याप कोणतीही घटना नोंदलेली नाही',
        emptyBody: 'प्रकरण पुढे सरकल्यावर निश्चित घटना येथे दिसतील.',
        officialEventBadge: 'अधिकृत घटना',
        citizenProvidedBadge: 'नागरिक अद्यतन',
        loadOlderBtn: 'जुन्या घटना लोड करा',
        loadingMoreBtn: 'लोड होत आहे…',
      },
      evidence: {
        eyebrow: 'नोंदवलेला पुरावा',
        heading: 'संबंधित प्रकरण फायली',
        subtitle: 'या तक्रारीसोबत नोंदलेल्या केवळ-वाचनीय पुरावा नोंदी.',
        loadingTitle: 'नोंदवलेला पुरावा लोड होत आहे',
        loadingBody: 'नोंदवलेल्या पुराव्याचा मेटाडेटा मागवला जात आहे.',
        unavailableTitle: 'नोंदवलेला पुरावा अनुपलब्ध आहे',
        errorTitle: 'नोंदवलेला पुरावा लोड करता आला नाही',
        emptyTitle: 'कोणताही नोंदवलेला पुरावा नाही',
        emptyBody: 'या तक्रार नोंदीसोबत सध्या कोणतीही फाइल नोंदलेली नाही.',
        inspectBtn: 'पहा',
        inspectModalTitle: 'नोंदवलेला पुरावा तपासणी',
        registeredReadOnlyBadge: 'नोंदवलेली नोंद (केवळ-वाचनीय)',
        evidenceIdLabel: 'सर्व्हर पुरावा आयडी',
        mimeTypeLabel: 'प्रकार व आकार',
        uploadedAtLabel: 'नोंद वेळ',
        citizenNoteLabel: 'नागरिक नोंद',
        readOnlyIntegrityNote:
          'नोंदवलेला पुरावा ब्राउझरमधून परस्पर बदलता किंवा काढता येत नाही.',
        pdfMetadataOnlyNote:
          'ब्राउझर सुरक्षेसाठी PDF दस्तऐवज येथे केवळ मेटाडेटा नोंद म्हणून दाखवले आहेत.',
        previewUnavailableNote:
          'या नोंदवलेल्या घटकासाठी कोणतीही अधिकृत इनलाइन पूर्वावलोकन URL उपलब्ध नाही.',
        previewDecodeError: 'हा मीडिया घटक ब्राउझर पूर्वावलोकनात उघडता आला नाही.',
        openAuthorizedFileBtn: 'अधिकृत फाइल उघडा',
      },
      communication: {
        requestsEyebrow: 'कारवाई आवश्यक',
        requestsHeading: 'माहिती विनंत्या',
        noInfoRequests: 'कोणतीही प्रलंबित विभागीय माहिती विनंती नाही.',
        requestOpenBadge: 'खुली विनंती',
        requestAnsweredBadge: 'उत्तर दिले',
        requestClosedBadge: 'बंद',
        officialSenderFallback: 'विभागीय कक्ष',
        duePrefix: 'अंतिम दिनांक:',
        respondActionBtn: 'विनंतीला उत्तर द्या',
        eyebrow: 'प्रकरण पत्रव्यवहार',
        heading: 'संवाद नोंद',
        loadingTitle: 'प्रकरण संवाद लोड होत आहे',
        loadingBody: 'नागरिक आणि विभागीय पत्रव्यवहार मागवला जात आहे.',
        unavailableTitle: 'प्रकरण संवाद अनुपलब्ध आहे',
        errorTitle: 'संवाद लोड करता आला नाही',
        emptyTitle: 'अद्याप कोणताही पत्रव्यवहार नोंदलेला नाही',
        emptyBody: 'अधिकृत विभागीय संदेश आणि नागरिक उत्तरे येथे दिसतील.',
        senderCitizenBadge: 'नागरिक',
        senderDepartmentBadge: 'विभागीय कक्ष',
        senderSystemBadge: 'अधिकृत सूचना',
        loadMoreBtn: 'अधिक संवाद लोड करा',
        loadingMoreBtn: 'लोड होत आहे…',
        composerEyebrow: 'पूरक प्रतिसाद',
        composerUnavailableBody:
          'या प्रकरण स्थितीसाठी पूरक प्रतिसाद पाठवणे सध्या अनुपलब्ध किंवा अनुमत नाही.',
        respondingToPrefix: 'उत्तर संदर्भ:',
        clearTargetBtn: 'निवड काढा',
        uncertainTitle: 'प्रतिसाद पाठवण्याची स्थिती अनिश्चित आहे',
        uncertainBody:
          'त्वरित पुन्हा पाठवू नका. सर्व्हरला तुमचा मागील प्रतिसाद मिळाला का ते आधी तपासा.',
        reconcileBtn: 'स्थिती तपासा',
        dismissWarningBtn: 'बंद करा',
        composerLabel: 'अतिरिक्त स्पष्टीकरण किंवा उत्तर',
        composerPlaceholder: 'या प्रकरणासाठी मागवलेले स्पष्टीकरण साध्या मजकुरात लिहा...',
        stagedFilesHeading: 'स्थानिक पूरक फायली (अद्याप पाठवलेल्या नाहीत)',
        stagedNotRegisteredBadge: 'स्थानिक पातळीवर ठेवलेल्या',
        removeStagedAria: 'स्थानिक पूरक फाइल काढा',
        stagedNotePlaceholder: 'या फाइलबाबत ऐच्छिक टीप',
        attachFileBtn: 'पूरक फाइल जोडा',
        attachmentsNotAuthorizedNote:
          'फायली जोडणे केवळ प्रकरण कक्षाने मागितल्यास किंवा अनुमती दिल्यास उपलब्ध असते.',
        submittingBtn: 'प्रतिसाद पाठवत आहे…',
        submitBtn: 'प्रतिसाद पाठवा',
      },
      resolution: {
        sectionEyebrow: 'अधिकृत निकाल',
        sectionHeading: 'निर्णय व निवारण',
        sectionSubtitle: 'तुमच्या तक्रारीचा अधिकृत निकाल आणि उपलब्ध पुढील पावले पहा.',
        loadingTitle: 'निर्णय नोंद लोड होत आहे',
        loadingBody: 'अधिकृत निर्णय तपशील आणि अनुमत पुढील कृती मागवल्या जात आहेत.',
        unavailableTitle: 'अधिकृत निर्णय माहिती सध्या अनुपलब्ध आहे',
        unavailableBody:
          'अधिकृत प्रकरण सेवा जोडल्यानंतर निर्णय तपशील आणि उपलब्ध पुढील पर्याय येथे दिसतील.',
        errorTitle: 'निर्णय तपशील लोड करता आला नाही',
        emptyTitle: 'अद्याप कोणताही निर्णय उपलब्ध नाही',
        emptyBody: 'या तक्रारीसाठी अद्याप कोणताही अधिकृत निर्णय नोंदवला गेलेला नाही.',
        staleNotice: 'पूर्वी लोड केलेली निर्णय माहिती दाखवली आहे; ताजे रिफ्रेश पूर्ण झाले नाही.',
        malformedResponse: 'सेवेकडून मिळालेला निर्णय डेटा अपूर्ण किंवा अवैध होता.',
        viewResolutionBtn: 'निर्णय पहा',
        officialOutcomeEyebrow: 'अधिकृत निकाल',
        defaultDecisionTitle: 'अधिकृत निर्णय',
        currentVersionBadge: 'सध्याचा निर्णय',
        historicalVersionBadge: 'ऐतिहासिक निर्णय',
        versionPrefix: 'आवृत्ती',
        inspectingHistoricalNotice:
          'तुम्ही मागील निर्णय आवृत्ती पाहत आहात. सध्याच्या पुढील कृती केवळ सध्याच्या निर्णयावर लागू होतात.',
        returnCurrentDecisionBtn: 'सध्याचा निर्णय पहा',
        decisionStatementLabel: 'अधिकृत निर्णय विधान',
        issuingAuthorityLabel: 'निर्णय देणारा प्राधिकारी',
        authorityUndisclosed: 'जाहीर नाही',
        issuedAtLabel: 'निर्णय दिनांक',
        dateUndisclosed: 'नमूद नाही',
        decisionRefLabel: 'निर्णय संदर्भ',
        reasoningHeading: 'निर्णयामागील कारणमीमांसा',
        noReasoningProvided: 'उपलब्ध नोंदीमध्ये कोणतीही अतिरिक्त कारणमीमांसा दिलेली नाही.',
        policyRefsLabel: 'संदर्भित धोरणे',
        recordedActionsHeading: 'नोंदवलेल्या कृती',
        obligationsHeading: 'नागरिकासाठी प्रलंबित जबाबदाऱ्या',
        obligationPendingBadge: 'कृती आवश्यक',
        obligationCompletedBadge: 'पूर्ण',
        obligationUnknownBadge: 'स्थिती अज्ञात',
        dueByPrefix: 'अंतिम दिनांक:',
        documentsHeading: 'अधिकृत दस्तऐवज',
        documentsLoadingTitle: 'अधिकृत दस्तऐवज लोड होत आहेत',
        documentsLoadingBody: 'अधिकृत निर्णय दस्तऐवज तपासले जात आहेत.',
        noDocumentsBody: 'या निर्णय नोंदीसोबत कोणतेही अधिकृत दस्तऐवज जोडलेले नाहीत.',
        viewDocumentBtn: 'पहा',
        downloadDocumentBtn: 'अधिकृत फाइल उघडा',
        documentModalTitle: 'अधिकृत निर्णय दस्तऐवज',
        officialDocumentBadge: 'अधिकृत दस्तऐवज (केवळ-वाचनीय)',
        documentIdLabel: 'दस्तऐवज आयडी',
        signatureMetaLabel: 'स्वाक्षरी मेटाडेटा',
        documentReadOnlyNote: 'अधिकृत दस्तऐवज संबंधित प्राधिकरणाने जारी केलेल्या केवळ-वाचनीय नोंदी आहेत.',
        decisionHistoryHeading: 'निर्णय इतिहास',
        noHistoryBody: 'मागील कोणतीही निर्णय आवृत्ती नोंदलेली नाही.',
        viewingDecisionBtn: 'पाहत आहात',
        inspectDecisionBtn: 'आवृत्ती पहा',
        followUpRecordsHeading: 'नोंदवलेल्या पुढील कृती',
        appealRecordPrefix: 'अपील',
        reopeningRecordPrefix: 'प्रकरण पुन्हा उघडण्याची विनंती',
        feedbackRecordPrefix: 'नागरिक अभिप्राय',
        noFeedbackHistoryBody: 'या निर्णयासाठी अद्याप कोणताही नागरिक अभिप्राय नोंदलेला नाही.',
        noAppealsBody: 'या तक्रारीसाठी कोणतेही अपील नोंदलेले नाही.',
        noReopeningsBody: 'या तक्रारीसाठी प्रकरण पुन्हा उघडण्याची कोणतीही विनंती नोंदलेली नाही.',
        feedbackUnavailableNote: 'अभिप्राय नोंदी सध्या अनुपलब्ध आहेत.',
        appealUnavailableNote: 'अपील इतिहास सध्या अनुपलब्ध आहे.',
        reopeningUnavailableNote: 'प्रकरण पुन्हा उघडण्याचा इतिहास सध्या अनुपलब्ध आहे.',
        nextStepsHeading: 'तुमची पुढील पावले',
        nextStepsSubtitle: 'या नोंदीसाठी सध्या अनुमत असलेल्या कृतीच खाली दाखवल्या आहेत.',
        historicalActionsDisabledNote:
          'उपलब्ध पुढील कृती पाहण्यासाठी सध्याच्या निर्णय आवृत्तीकडे परत या.',
        noAuthorizedNextStepsNote: 'या दृश्यामध्ये सध्या कोणतीही अतिरिक्त पुढील कृती अनुमत नाही.',
        continuedAssistanceNote: 'सामान्य मार्गदर्शन आणि सुरक्षितता माहिती स्वतंत्रपणे उपलब्ध आहे.',
        openHelpBtn: 'मदत व सहाय्य',
        stepSupplementalInfo: 'अतिरिक्त माहिती द्या',
        stepAcknowledge: 'प्राप्ती मान्य करा',
        stepClarification: 'स्पष्टीकरण मागा',
        stepAppeal: 'अपील दाखल करा',
        stepReopening: 'प्रकरण पुन्हा उघडण्याची विनंती करा',
        stepFeedback: 'अभिप्राय नोंदवा',
        stepViewDocuments: 'अधिकृत दस्तऐवज पहा',
        stepViewFollowups: 'पुढील कृती नोंद पहा',
        feedbackModalTitle: 'या निर्णयावर अभिप्राय द्या',
        clarificationModalTitle: 'स्पष्टीकरणाची विनंती करा',
        acknowledgementModalTitle: 'अधिकृत निर्णयाची प्राप्ती मान्य करा',
        appealModalTitle: 'अपील दाखल करा',
        reopeningModalTitle: 'प्रकरण पुन्हा उघडण्याची विनंती करा',
        feedbackDisclosure:
          'अभिप्राय दिल्याने तुमचा अनुभव नोंदवला जातो; यामुळे निर्णय स्वीकारणे, हक्क सोडणे किंवा अपील करणे आपोआप होत नाही.',
        clarificationDisclosure:
          'स्पष्टीकरण विनंतीमुळे संबंधित कक्ष निर्णय स्पष्ट करतो; ती अपील नसून प्रकरण आपोआप पुन्हा उघडत नाही.',
        acknowledgementDisclosure:
          'प्राप्ती मान्य करणे म्हणजे केवळ तुम्हाला या निर्णयाची सूचना मिळाल्याची नोंद होते; यामुळे तुमचे पुनरावलोकन किंवा अपील हक्क संपुष्टात येत नाहीत.',
        appealDisclosure:
          'अपील दाखल करणे ही अधिकृत धोरणांनुसार औपचारिक पुनरावलोकन विनंती आहे आणि निर्णय बदलला जाईलच याची हमी देत नाही.',
        reopeningDisclosure:
          'प्रकरण पुन्हा उघडण्याची विनंती ही प्राधिकरणाकडे पुनर्विचाराची मागणी करते; त्यामुळे तक्रार आपोआप पुन्हा उघडली जात नाही.',
        targetDecisionLabel: 'लक्ष्य निर्णय',
        actionUnavailableNote: 'ही पुढील कृती सध्या या निर्णयासाठी अनुपलब्ध किंवा अनुमत नाही.',
        decisionConflictNotice:
          'तुम्ही तयारी करत असताना अधिकृत निर्णय अद्यतनित झाला आहे. कृपया सादर करण्यापूर्वी सध्याचा निर्णय तपासून पुन्हा संमती द्या.',
        actionUncertainTitle: 'विनंती सादर झाल्याची खात्री होऊ शकली नाही',
        actionUncertainBody:
          'तुमची विनंती कदाचित सर्व्हरपर्यंत पोहोचली असेल. दुहेरी विनंती पाठवण्याऐवजी स्थिती तपासा.',
        reconcileActionBtn: 'स्थिती तपासा',
        appealTextLabel: 'नागरिकाने लिहिलेला अपीलाचा आधार',
        reopeningTextLabel: 'नागरिकाने लिहिलेले पुन्हा उघडण्याचे कारण',
        clarificationTextLabel: 'आवश्यक प्रश्न किंवा स्पष्टीकरण',
        acknowledgementNoteLabel: 'ऐच्छिक प्राप्ती नोंद',
        feedbackTextLabel: 'तुमचा अभिप्राय (ऐच्छिक तपशील)',
        actionTextPlaceholder: 'साध्या मजकुरात स्पष्टपणे लिहा...',
        stagedAttachmentsLabel: 'स्थानिक पूरक फायली (अपलोड केलेल्या नाहीत)',
        stagedLocalBadge: 'मेमरीत ठेवलेल्या',
        attachSupportingBtn: 'पूरक फाइल जोडा',
        defaultConfirmationLabel:
          'मी माझे निवेदन तपासले आहे आणि ही पुढील विनंती सादर करण्याची संमती देतो/देते.',
        snapshotConfirmedNote: 'संमती स्नॅपशॉट मेमरीत सुरक्षित केला',
        closeBtn: 'बंद करा',
        submittingActionBtn: 'सादर होत आहे…',
        submitActionBtn: 'सादर करा',
        actionAcknowledgedNote: 'तुमच्या पुढील कृतीची नोंद मान्य झाली आहे.',
        dismissOutcomeBtn: 'बंद करा',
        leaveUnresolvedTitle: 'जतन न केलेल्या मसुद्यासह किंवा अनिश्चित कृतीसह प्रकरण सोडायचे?',
        leaveUnresolvedBody:
          'या टॅबच्या मेमरीत तुमचा न पाठवलेला पुढील मसुदा किंवा अनिश्चित तपासणी आहे. हे प्रकरण सोडल्यास ती माहिती जाईल.',
        leaveUnresolvedConfirm: 'प्रकरण सोडा',
        leaveUnresolvedCancel: 'प्रकरणात रहा',
      },
    },
    notifications: {
      eyebrow: 'माहितीपूर्ण रहा',
      refreshBtn: 'रिफ्रेश करा',
      refreshingBtn: 'रिफ्रेश होत आहे…',
      preferencesBtn: 'प्राधान्ये',
      loadingTitle: 'अपडेट्स तपासत आहे',
      loadingBody: 'CIPHER कडून अधिकृत सूचना मागवल्या जात आहेत.',
      errorTitle: 'अपडेट्स मिळवता आले नाहीत',
      retryBtn: 'पुन्हा प्रयत्न करा',
      emptyTitle: 'तुम्ही पूर्णपणे अद्ययावत आहात.',
      emptyBody: 'तुमच्या सध्याच्या अधिकृत कक्षेत कोणतीही नवीन सूचना नाही.',
      staleNotice: 'पूर्वी लोड केलेली अद्यतने दाखवली आहेत; ताजे रिफ्रेश अयशस्वी झाले.',
      filtersAriaLabel: 'अपडेट्स फिल्टर करा',
      filterAll: 'सर्व अपडेट्स',
      filterActionRequired: 'कारवाई आवश्यक',
      filterUnread: 'न वाचलेले',
      localFilterScopeNote: 'फिल्टर केवळ या दृश्यात सध्या लोड केलेल्या अद्यतनांवर लागू होतात.',
      emptyFilterTitle: 'लोड केलेल्या यादीत जुळणारी सूचना नाही',
      emptyFilterBody: 'लोड केलेल्या नोंदींमध्ये या फिल्टरशी जुळणारे कोणतेही अद्यतन नाही.',
      clearFilterBtn: 'सर्व अपडेट्स दाखवा',
      unreadBadge: 'न वाचलेले',
      readBadge: 'वाचलेले',
      actionRequiredBadge: 'कारवाई आवश्यक',
      urgentBadge: 'तातडीचे',
      deadlineLabel: 'अंतिम दिनांक',
      inspectBtn: 'पहा',
      markReadBtn: 'वाचलेले म्हणून चिन्हांकित करा',
      markUnreadBtn: 'न वाचलेले माना',
      updatingReadBtn: 'अद्यतनित होत आहे…',
      readMutationUncertain: 'सर्व्हरवर वाचन स्थिती बदलली का ते निश्चित होऊ शकले नाही.',
      reconcileReadBtn: 'स्थिती तपासा',
      loadMoreBtn: 'अधिक लोड करा',
      loadingMoreBtn: 'लोड होत आहे…',
      supportingGuidance:
        'अद्यतने तुमच्या नोंदवलेल्या तक्रारींमधील घडामोडी सांगतात. सूचना वाचल्याने अधिकृत तक्रार नोंद उघडणे किंवा औपचारिक उत्तर देणे पूर्ण होत नाही.',
      detailModalTitle: 'सूचना तपशील',
      timestampLabel: 'नोंद वेळ',
      sourceAuthorityLabel: 'स्रोत',
      caseReferenceLabel: 'तक्रार संदर्भ',
      actionRequiredDisclosure:
        'ही सूचना दर्शवते की प्रकरण कार्यक्षेत्रात कार्यवाही आवश्यक आहे.',
      navPreferencesBtn: 'प्राधान्ये उघडा',
      navHelpBtn: 'मदत व सहाय्य',
      navCaseOverviewBtn: 'प्रकरण उघडा',
      navCaseJourneyBtn: 'प्रवास पहा',
      navCaseEvidenceBtn: 'पुरावा पहा',
      navCaseCommunicationBtn: 'संवाद उघडा',
      navCaseResolutionBtn: 'निर्णय पहा',
      categories: {
        registration: 'नोंदणी',
        case_development: 'प्रकरण प्रगती',
        departmental_communication: 'विभागीय संवाद',
        information_request: 'माहिती विनंती',
        evidence_update: 'पुरावा अद्यतन',
        resolution_decision: 'निर्णय आदेश',
        decision_amendment: 'निर्णय सुधारणा',
        appeal_update: 'अपील अद्यतन',
        reopening_update: 'पुनः उघडणे अद्यतन',
        administrative: 'प्रशासकीय सूचना',
        other: 'अद्यतन',
      },
    },
    preferences: {
      sessionCheckingTitle: 'सत्र स्थिती तपासत आहे',
      sessionCheckingBody: 'नागरिक प्रमाणीकरण आणि प्रोफाइल उपलब्धता तपासली जात आहे.',
      sessionUnavailableTitle: 'सत्र आणि प्रोफाइल माहिती अनुपलब्ध आहे',
      sessionUnavailableBody:
        'या बिल्डमध्ये प्रमाणीकरण आणि प्रोफाइल सेवा जोडलेल्या नाहीत. कोणतीही बनावट ओळख किंवा खाते तपशील दाखवले जात नाहीत.',
      sessionErrorTitle: 'सत्र पडताळता आले नाही',
      authenticatedCitizenFallback: 'प्रमाणित नागरिक',
      sessionIdPrefix: 'सत्र आयडी',
      displayLanguageHeading: 'प्रदर्शन भाषा पसंती',
      displayLanguageNote:
        'तुमच्या लिहिलेल्या निवेदनांमध्ये कोणताही बदल न करता इंटरफेस मजकूर त्वरित इंग्रजी, हिंदी व मराठीत बदलतो.',
      legacyStorageHeading: 'जुना प्रोटोटाइप ब्राउझर साठा',
      legacyStorageDesc:
        'या डिव्हाइसवर आधीचा प्रोटोटाइप डेटा (cipher_portal_state_v1) आहे. सध्याचे पोर्टल तो वापरत नाही आणि तुम्ही तो काढू शकता.',
      clearLegacyBtn: 'जुना नागरिक डेटा साफ करा',
      legacyClearedNote:
        'जुना प्रोटोटाइप ब्राउझर डेटा (cipher_portal_state_v1) साफ केला आहे.',
      eyebrow: 'संवाद नियंत्रण',
      heading: 'संवाद प्राधान्ये',
      subtitle: 'समर्थित असल्यास CIPHER तुम्हाला कसे कळवेल ते निवडा.',
      loadingTitle: 'संवाद प्राधान्ये लोड होत आहेत',
      loadingBody: 'अधिकृत माध्यमे, सूचना प्रकार आणि संमती सेटिंग्ज तपासल्या जात आहेत.',
      errorTitle: 'प्राधान्ये लोड करता आली नाहीत',
      retryBtn: 'पुन्हा प्रयत्न करा',
      unavailableTitle: 'संवाद प्राधान्ये सध्या अनुपलब्ध आहेत',
      unavailableBody:
        'बॅकएंड प्राधान्य सेवा जोडलेली नसल्याने माध्यम पडताळणी, प्राधान्ये आणि संमती नियंत्रणे अक्षम आहेत.',
      staleNotice: 'पूर्वी लोड केलेली प्राधान्ये दाखवली आहेत.',
      malformedResponse: 'सेवेकडून अवैध प्राधान्य डेटा प्राप्त झाला.',
      channelsHeading: 'संवाद माध्यमे',
      statusUnavailableBadge: 'अनुपलब्ध',
      channelInPortal: 'पोर्टल अद्यतने',
      channelEmail: 'ईमेल सूचना',
      channelTelegram: 'Telegram अद्यतने',
      channelWhatsApp: 'WhatsApp अद्यतने',
      inPortalDesc: 'अधिकृत नोंदी आणि अद्यतने तुमच्या CIPHER पोर्टलमध्ये उपलब्ध राहतात.',
      emailDesc: 'पडताळलेला सूचना ईमेल आणि संमती या बिल्डमध्ये जोडलेल्या नाहीत.',
      telegramDesc: 'मर्यादित Telegram जोडणी ही तक्रार नोंदणीपेक्षा स्वतंत्र असून सध्या अनुपलब्ध आहे.',
      whatsappDesc: 'पडताळलेली WhatsApp सूचना जोडणी आणि संमती सध्या अनुपलब्ध आहेत.',
      removeChannelBtn: 'जोडणी काढा',
      removeChannelConfirmTitle: 'जोडलेले संवाद माध्यम काढायचे?',
      removeChannelConfirmBody:
        'ही जोडणी काढल्याने या माध्यमावरील पुढील सूचना थांबतील. मागील नोंदी कायम राहतील.',
      categoriesHeading: 'अद्यतनांचे प्रकार',
      mandatoryBadge: 'अनिवार्य',
      commLanguageHeading: 'सूचना भाषा पसंती',
      commLanguageNote:
        'ही तुमच्या स्क्रीन प्रदर्शन भाषेपेक्षा वेगळी असून समर्थित असल्यास पुढील संदेशांवर लागू होते.',
      consentHeading: 'संमती व गोपनीयता प्रकटीकरण',
      grantConsentBtn: 'संमती द्या',
      withdrawConsentBtn: 'संमती मागे घ्या',
      unsavedChangesLabel: 'तुमच्याकडे जतन न केलेले प्राधान्य बदल आहेत.',
      discardBtn: 'बदल रद्द करा',
      saveBtn: 'बदल जतन करा',
      savingBtn: 'जतन होत आहे…',
      versionConflictNotice:
        'तुम्ही बदल करत असताना प्राधान्ये इतरत्र बदलली आहेत. बदल लागू करण्यापूर्वी नवीनतम जतन केलेली प्राधान्ये लोड करा.',
      reloadLatestBtn: 'नवीनतम लोड करा',
      saveUncertainBody: 'तुमचे प्राधान्य बदल जतन झाले की नाही याची खात्री होऊ शकली नाही.',
      savedConfirmedNote: 'तुमची संवाद प्राधान्ये जतन केली आहेत.',
    },
  },
};
