(() => {
  const root = document.getElementById('exam-app');
  if (!root) return;

  const token = root.dataset.token;
  const csrf = root.dataset.csrf;
  const maxViolations = Number(root.dataset.maxViolations || 3);
  const intro = document.getElementById('intro-screen');
  const workspace = document.getElementById('workspace-screen');
  const locked = document.getElementById('locked-screen');
  const nameInput = document.getElementById('candidate-name');
  const rollInput = document.getElementById('candidate-roll');
  const startButton = document.getElementById('start-exam');
  const finishButton = document.getElementById('finish-exam');
  const timer = document.getElementById('exam-timer');
  const iframe = document.getElementById('google-form-frame');
  const monitorStatus = document.getElementById('monitor-status');
  const mobileNote = document.getElementById('mobile-monitor-note');

  const userAgent = navigator.userAgent || '';
  const isAndroid = /Android/i.test(userAgent);
  const isAppleMobile = /iPhone|iPad|iPod/i.test(userAgent);
  const isCoarsePointer = Boolean(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
  const isMobileBrowser = isAndroid || isAppleMobile || isCoarsePointer;
  const mobileLabel = isAndroid ? 'Android browser' : (isAppleMobile ? 'iOS browser' : 'mobile browser');

  let examKey = '';
  let deadline = 0;
  let timerInterval = null;
  let active = false;
  let lockedOut = false;
  let lastBlurAt = 0;
  let lastHiddenAt = 0;
  let lastFocusSignalAt = 0;
  let lastFullscreenState = Boolean(document.fullscreenElement);
  let violationCount = 0;
  let mobileWasBackgrounded = false;
  let mobileBackgroundPromise = null;
  let mobileNoticeTimer = null;

  const eventUrl = `/api/exam/${encodeURIComponent(token)}/event`;

  async function sendEvent(eventType, details = '', options = {}) {
    if (!examKey || lockedOut) return null;
    try {
      const response = await fetch(eventUrl, {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': csrf,
          'X-Exam-Key': examKey
        },
        body: JSON.stringify({ event_type: eventType, details: String(details).slice(0, 220) }),
        keepalive: Boolean(options.keepalive) || ['page_exit', 'mobile_background'].includes(eventType)
      });
      const result = await response.json();
      if (result.violation_count !== undefined) violationCount = result.violation_count;
      if (result.terminated) {
        lockExam('Exam session locked', 'The configured violation policy was reached. Your exam session has been locked. Contact the exam administrator.');
      }
      if (result.completed) {
        lockExam('Time is over', 'The exam timer has ended. Please contact the exam administrator if you need assistance.');
      }
      if (eventType === 'time_expired' && result.deadline && !result.completed) {
        deadline = result.deadline;
        active = true;
        updateTimer();
      }
      return result;
    } catch (_) {
      if (monitorStatus) {
        monitorStatus.textContent = '● CONNECTION INTERRUPTED';
        monitorStatus.title = 'The event could not be confirmed by the server. It may be retried when the page returns.';
      }
      return null;
    }
  }

  function showMobileNotice(message) {
    if (!mobileNote) return;
    mobileNote.textContent = message;
    mobileNote.classList.remove('hidden');
    if (mobileNoticeTimer) clearTimeout(mobileNoticeTimer);
    mobileNoticeTimer = setTimeout(() => mobileNote.classList.add('hidden'), 6500);
  }

  function lockExam(title, message) {
    if (lockedOut) return;
    lockedOut = true;
    active = false;
    if (timerInterval) clearInterval(timerInterval);
    document.getElementById('lock-title').textContent = title;
    document.getElementById('lock-message').textContent = message;
    workspace.classList.add('hidden');
    intro.classList.add('hidden');
    locked.classList.remove('hidden');
    iframe.src = 'about:blank';
    try {
      if (navigator.keyboard && typeof navigator.keyboard.unlock === 'function') navigator.keyboard.unlock();
      if (document.fullscreenElement && document.exitFullscreen) document.exitFullscreen();
    } catch (_) {}
  }

  async function enableEscapeKeyLock() {
    // Keyboard Lock is progressive enhancement and is generally not available on mobile.
    const keyboard = navigator.keyboard;
    if (!document.fullscreenElement || !keyboard || typeof keyboard.lock !== 'function') return false;
    try {
      await keyboard.lock(['Escape']);
      if (monitorStatus) {
        monitorStatus.textContent = '● MONITORING + ESC LOCK';
        monitorStatus.title = 'Escape key capture is active. A long press may still exit fullscreen as an emergency browser action.';
        monitorStatus.dataset.escapeLock = 'active';
      }
      return true;
    } catch (_) {
      if (monitorStatus) {
        monitorStatus.textContent = isMobileBrowser ? '● MOBILE MONITORING' : '● MONITORING ACTIVE';
        monitorStatus.title = 'Keyboard Lock is unavailable. Fullscreen exit will be monitored where supported.';
        monitorStatus.dataset.escapeLock = 'unavailable';
      }
      return false;
    }
  }

  function updateTimer() {
    const remaining = Math.max(0, Math.ceil(deadline - Date.now() / 1000));
    const minutes = Math.floor(remaining / 60);
    const seconds = remaining % 60;
    timer.textContent = `${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
    timer.parentElement.classList.toggle('warning', remaining <= 300);
    if (remaining <= 0 && active) {
      active = false;
      sendEvent('time_expired', 'Timer reached zero').then((result) => {
        if (!result || !result.deadline || result.completed) {
          if (!lockedOut) lockExam('Time is over', 'The configured exam duration has ended. Your answers, if submitted, remain with Google Forms.');
        }
      });
    }
  }

  startButton.addEventListener('click', async () => {
    const candidateName = nameInput.value.trim();
    if (candidateName.length < 2) {
      nameInput.focus();
      nameInput.setCustomValidity('Enter your full name to begin.');
      nameInput.reportValidity();
      return;
    }
    nameInput.setCustomValidity('');
    startButton.disabled = true;
    startButton.innerHTML = 'INITIALIZING SESSION <span>…</span>';

    try {
      // Request fullscreen during the user gesture. Some mobile browsers do not support it.
      if (document.documentElement.requestFullscreen) {
        try { await document.documentElement.requestFullscreen(); } catch (_) { /* Best-effort only. */ }
      }
      const response = await fetch(`/api/exam/${encodeURIComponent(token)}/start`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf },
        body: JSON.stringify({
          candidate_name: candidateName,
          candidate_roll: rollInput.value.trim(),
          client_platform: isAndroid ? 'android' : (isAppleMobile ? 'ios' : (isMobileBrowser ? 'mobile' : 'desktop'))
        })
      });
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error(result.error || 'Could not start exam session.');

      examKey = result.session_key;
      deadline = result.deadline;
      active = true;
      document.getElementById('candidate-label').textContent = candidateName;
      intro.classList.add('hidden');
      workspace.classList.remove('hidden');
      iframe.src = root.dataset.embedUrl;

      if (monitorStatus) {
        monitorStatus.textContent = isAndroid ? '● ANDROID MONITORING' : (isMobileBrowser ? '● MOBILE MONITORING' : '● MONITORING ACTIVE');
        monitorStatus.title = isMobileBrowser
          ? 'Backgrounding the browser or locking the screen may be recorded when the page becomes hidden. This does not lock the operating system.'
          : 'Hidden-tab events are violations. Window-focus changes are audit-only because Google Forms iframe interaction can also trigger them.';
      }
      if (isMobileBrowser) {
        if (!document.fullscreenElement) {
          showMobileNotice('Mobile monitoring is active, but this browser did not enter fullscreen. Switching apps or locking the screen may still be recorded.');
        } else {
          showMobileNotice('Mobile monitoring is active. Leaving the browser or locking the screen may be recorded as an exam event.');
        }
      }
      updateTimer();
      timerInterval = setInterval(updateTimer, 1000);
    } catch (error) {
      alert(error.message || 'Unable to start the exam. Please refresh and retry.');
      startButton.disabled = false;
      startButton.innerHTML = 'START EXAM <span>→</span>';
    }
  });

  document.addEventListener('visibilitychange', async () => {
    if (!active || lockedOut) return;

    if (document.hidden) {
      const now = Date.now();
      if (now - lastHiddenAt <= 1800) return;
      lastHiddenAt = now;
      lastFocusSignalAt = now;

      if (isMobileBrowser) {
        mobileWasBackgrounded = true;
        mobileBackgroundPromise = sendEvent(
          'mobile_background',
          `${mobileLabel} became hidden; possible app switch, browser background, or screen lock`,
          { keepalive: true }
        );
      } else {
        sendEvent('visibility_hidden', 'Document visibility changed to hidden');
      }
      return;
    }

    // Android/iOS browsers often suspend timers while another app is in front.
    // Recalculate from the server-issued absolute deadline as soon as we return.
    updateTimer();
    if (isMobileBrowser && mobileWasBackgrounded) {
      mobileWasBackgrounded = false;
      const backgroundResult = await mobileBackgroundPromise;
      if (!backgroundResult || !backgroundResult.ok) {
        // Best-effort retry in case the browser suspended the original keepalive request.
        const retry = await sendEvent('mobile_background', `${mobileLabel} background event retry after returning to the exam`, { keepalive: true });
        if (retry && retry.violation_count !== undefined) violationCount = retry.violation_count;
      }
      if (lockedOut || !active) return;
      const resumeResult = await sendEvent('mobile_resume', `${mobileLabel} returned to the exam page after background activity`);
      if (lockedOut || (resumeResult && resumeResult.terminated)) return;
      if (monitorStatus) monitorStatus.textContent = '● MOBILE EVENT LOGGED';
      showMobileNotice(`Background activity detected. The event has been sent to the exam server. Recorded violations: ${violationCount}.`);
    }
  });

  window.addEventListener('blur', () => {
    if (!active || lockedOut || isMobileBrowser) return;
    const now = Date.now();
    if (now - lastBlurAt > 2200 && now - lastFocusSignalAt > 1800) {
      lastBlurAt = now;
      lastFocusSignalAt = now;

      // Clicking or typing inside Google Forms transfers focus to its
      // cross-origin iframe and can fire window.blur on the parent page.
      // Keep this event in the audit trail, but the server treats it as
      // informational. Actual tab/page hiding remains a separate violation.
      const focusTarget = document.activeElement === iframe
        ? 'focus moved into the embedded Google Forms iframe'
        : 'browser window lost focus; target cannot be identified reliably';
      sendEvent('window_blur', focusTarget);
    }
  });

  document.addEventListener('fullscreenchange', () => {
    const isFullscreen = Boolean(document.fullscreenElement);
    if (isFullscreen) {
      enableEscapeKeyLock();
    } else {
      try {
        if (navigator.keyboard && typeof navigator.keyboard.unlock === 'function') navigator.keyboard.unlock();
      } catch (_) {}
      if (active && !lockedOut && lastFullscreenState) {
        sendEvent('fullscreen_exit', 'Fullscreen mode was exited; browser or platform allowed the exit');
      }
    }
    lastFullscreenState = isFullscreen;
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && active && !lockedOut && document.fullscreenElement) {
      event.preventDefault();
      event.stopPropagation();
    }
  }, true);

  // These handlers apply to the ExamLock page, not inside Google's cross-origin iframe.
  ['copy', 'paste', 'cut'].forEach((action) => {
    document.addEventListener(action, (event) => {
      if (!active || lockedOut) return;
      event.preventDefault();
      sendEvent(`${action}_attempt`, `${action.toUpperCase()} event in ExamLock wrapper document`);
    }, true);
  });

  document.addEventListener('contextmenu', (event) => {
    if (!active || lockedOut) return;
    event.preventDefault();
    // Keep the existing wrapper context-menu restriction and violation log.
    // Google Forms is cross-origin and owns its iframe's internal events.
    sendEvent('context_menu', 'Context menu blocked in ExamLock wrapper document');
  }, true);

  document.addEventListener('keydown', (event) => {
    if (!active || lockedOut) return;
    const key = String(event.key || '').toLowerCase();
    const command = event.ctrlKey || event.metaKey;
    const blocked = (command && ['c', 'v', 'x', 'p', 's', 'u'].includes(key)) ||
      (event.ctrlKey && event.shiftKey && ['i', 'j', 'c'].includes(key)) || key === 'f12';
    if (blocked) {
      event.preventDefault();
      event.stopPropagation();
      sendEvent(key === 'c' ? 'copy_attempt' : key === 'v' ? 'paste_attempt' : key === 'x' ? 'cut_attempt' : 'restricted_shortcut', `Shortcut ${event.ctrlKey ? 'Ctrl+' : ''}${event.shiftKey ? 'Shift+' : ''}${event.key}`);
    }
  }, true);

  finishButton.addEventListener('click', async () => {
    if (!window.confirm('End this exam session? Google Forms may not submit an unfinished response.')) return;
    try {
      await fetch(`/api/exam/${encodeURIComponent(token)}/finish`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf, 'X-Exam-Key': examKey },
        body: JSON.stringify({})
      });
    } finally {
      lockExam('Session ended', 'You ended this exam session. Any submitted response remains stored in Google Forms.');
    }
  });

  window.addEventListener('pagehide', () => {
    if (!active || !examKey || lockedOut) return;
    fetch(eventUrl, {
      method: 'POST',
      credentials: 'same-origin',
      keepalive: true,
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf, 'X-Exam-Key': examKey },
      body: JSON.stringify({ event_type: 'page_exit', details: 'pagehide event fired' })
    }).catch(() => {});
  });
})();
