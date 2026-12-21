{
  const storageKey = 'rift-matchups-theme';
  const root = document.documentElement;
  const themeColor = document.querySelector('meta[name="theme-color"]');

  function applyTheme(theme) {
    root.dataset.theme = theme;
    themeColor.content = theme === 'dark' ? '#101526' : '#ffffff';
  }

  let savedTheme;
  try {
    savedTheme = localStorage.getItem(storageKey);
  } catch {
    // The default still works when browser storage is unavailable.
  }
  applyTheme(savedTheme === 'dark' ? 'dark' : 'light');

  document.addEventListener('DOMContentLoaded', () => {
    const button = document.querySelector('.theme-toggle');

    function updateButton() {
      const dark = root.dataset.theme === 'dark';
      button.setAttribute('aria-pressed', String(dark));
      const { t } = window.riftI18n;
      button.setAttribute('aria-label', t('夜間模式', '夜间模式', 'Dark mode'));
      button.title = dark
        ? t('切換為日間模式', '切换为日间模式', 'Switch to light mode')
        : t('切換為夜間模式', '切换为夜间模式', 'Switch to dark mode');
    }

    document.addEventListener('rift-languagechange', updateButton);
    button.addEventListener('click', () => {
      const theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
      applyTheme(theme);
      updateButton();
      try {
        localStorage.setItem(storageKey, theme);
      } catch {
        // The current page still switches when browser storage is unavailable.
      }
    });
    updateButton();
    button.hidden = false;
  }, { once: true });
}
