// ===========================================
// Tailwind CSS Configuration
// ===========================================

tailwind.config = {
    darkMode: "class",
    theme: {
        extend: {
            colors: {
                "primary": "#e2e2e2",
                "background-light": "#f7f7f7",
                "background-dark": "#191919",
            },
            fontFamily: {
                "display": ["Eb Garamond", "serif"],
                "sans": ["Public Sans", "sans-serif"]
            },
            borderRadius: {
                "DEFAULT": "0.25rem",
                "lg": "0.5rem",
                "xl": "0.75rem",
                "full": "9999px"
            },
        },
    },
}
