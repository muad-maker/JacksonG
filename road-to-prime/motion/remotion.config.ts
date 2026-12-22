import {Config} from '@remotion/cli/config';

// Nutzt den vorinstallierten Chromium (kein Download nötig).
Config.setBrowserExecutable(
  process.env.RTP_CHROME ??
    '/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell'
);
Config.setChromiumOpenGlRenderer('swangle');
Config.setConcurrency(4);
