/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        page: 'var(--bg-page)',
        surface: 'var(--bg-surface)',
        subtle: 'var(--bg-subtle)',
        line: 'var(--border)',
        'line-subtle': 'var(--border-subtle)',
        'text-1': 'var(--text-1)',
        'text-2': 'var(--text-2)',
        'text-3': 'var(--text-3)',
        accent: 'var(--accent)',
        'accent-bg': 'var(--accent-bg)',
        'warn-fg': 'var(--warn-fg)',
        'warn-bg': 'var(--warn-bg)',
        'danger-fg': 'var(--danger-fg)',
        'danger-bg': 'var(--danger-bg)',
        'ok-fg': 'var(--ok-fg)',
        'ok-bg': 'var(--ok-bg)',
        'info-fg': 'var(--info-fg)',
        'info-bg': 'var(--info-bg)',
      },
      fontFamily: {
        sans: 'var(--font-sans)',
        mono: 'var(--font-mono)',
      },
      fontSize: {
        display: ['var(--fs-display)', { lineHeight: 'var(--lh-display)', fontWeight: '600' }],
        h1: ['var(--fs-h1)', { lineHeight: 'var(--lh-h1)', fontWeight: '600' }],
        h2: ['var(--fs-h2)', { lineHeight: 'var(--lh-h2)', fontWeight: '600' }],
        body: ['var(--fs-body)', { lineHeight: 'var(--lh-body)' }],
        small: ['var(--fs-small)', { lineHeight: 'var(--lh-small)' }],
      },
      borderRadius: {
        card: 'var(--radius-card)',
        tag: 'var(--radius-tag)',
      },
      boxShadow: {
        popover: 'var(--shadow-popover)',
      },
      transitionDuration: {
        fast: 'var(--transition-fast)',
      },
    },
  },
  plugins: [],
}
