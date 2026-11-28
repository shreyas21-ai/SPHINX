import { createTheme } from '@mui/material/styles';

export const getTheme = (mode = 'light') => createTheme({
  palette: {
    mode,
    primary: {
      main: '#0284c7', // Healthcare Teal / Ocean Blue
      light: '#38bdf8',
      dark: '#0369a1',
      contrastText: '#ffffff',
    },
    secondary: {
      main: '#0d9488', // Emerald Mint
      light: '#2dd4bf',
      dark: '#0f766e',
      contrastText: '#ffffff',
    },
    background: {
      default: mode === 'light' ? '#f8fafc' : '#0b0f19',
      paper: mode === 'light' ? '#ffffff' : '#111827',
    },
    text: {
      primary: mode === 'light' ? '#0f172a' : '#f1f5f9',
      secondary: mode === 'light' ? '#475569' : '#94a3b8',
    },
    divider: mode === 'light' ? '#e2e8f0' : '#1e293b',
    action: {
      hover: mode === 'light' ? 'rgba(0, 0, 0, 0.04)' : 'rgba(255, 255, 255, 0.05)',
      selected: mode === 'light' ? 'rgba(2, 132, 199, 0.08)' : 'rgba(2, 132, 199, 0.2)',
    },
    error: {
      main: '#e11d48',
    },
    warning: {
      main: '#d97706',
    },
    success: {
      main: '#10b981',
    },
    info: {
      main: '#0284c7',
    },
  },
  typography: {
    fontFamily: ['Inter', 'Roboto', 'sans-serif'].join(','),
    h1: { fontFamily: 'Outfit, sans-serif', fontWeight: 700 },
    h2: { fontFamily: 'Outfit, sans-serif', fontWeight: 700 },
    h3: { fontFamily: 'Outfit, sans-serif', fontWeight: 600 },
    h4: { fontFamily: 'Outfit, sans-serif', fontWeight: 600 },
    h5: { fontFamily: 'Outfit, sans-serif', fontWeight: 600 },
    h6: { fontFamily: 'Outfit, sans-serif', fontWeight: 600 },
  },
  shape: {
    borderRadius: 10,
  },
  components: {
    MuiButton: {
      styleOverrides: {
        root: {
          textTransform: 'none',
          fontWeight: 600,
          borderRadius: 8,
          boxShadow: 'none',
          '&:hover': {
            boxShadow: '0 4px 12px rgba(2, 132, 199, 0.25)',
          },
        },
      },
    },
    MuiCard: {
      styleOverrides: {
        root: {
          borderRadius: 12,
          backgroundImage: 'none',
          boxShadow: mode === 'light'
            ? '0 1px 3px 0 rgba(0, 0, 0, 0.05), 0 1px 2px 0 rgba(0, 0, 0, 0.03)'
            : '0 4px 20px 0 rgba(0, 0, 0, 0.4)',
          border: mode === 'light' ? '1px solid #e2e8f0' : '1px solid #1e293b',
        },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
          backgroundColor: mode === 'light' ? '#ffffff' : '#111827',
        },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          borderRadius: 8,
          backgroundColor: mode === 'light' ? '#ffffff' : '#0f172a',
          '& .MuiOutlinedInput-notchedOutline': {
            borderColor: mode === 'light' ? '#cbd5e1' : '#334155',
          },
          '&:hover .MuiOutlinedInput-notchedOutline': {
            borderColor: mode === 'light' ? '#0284c7' : '#38bdf8',
          },
          '&.Mui-focused .MuiOutlinedInput-notchedOutline': {
            borderColor: '#0284c7',
            borderWidth: 2,
          },
          '&.Mui-disabled': {
            backgroundColor: mode === 'light' ? '#f1f5f9' : '#1e293b',
            '& .MuiOutlinedInput-notchedOutline': {
              borderColor: mode === 'light' ? '#e2e8f0' : '#334155',
            },
          },
        },
        input: {
          color: mode === 'light' ? '#0f172a' : '#f8fafc',
          '&::placeholder': {
            color: mode === 'light' ? '#94a3b8' : '#64748b',
            opacity: 1,
          },
          '&.Mui-disabled': {
            WebkitTextFillColor: mode === 'light' ? '#94a3b8' : '#64748b',
          },
          '&:-webkit-autofill': {
            WebkitBoxShadow: mode === 'light' ? '0 0 0 100px #ffffff inset !important' : '0 0 0 100px #0f172a inset !important',
            WebkitTextFillColor: mode === 'light' ? '#0f172a !important' : '#f8fafc !important',
            caretColor: mode === 'light' ? '#0f172a' : '#f8fafc',
            borderRadius: 'inherit',
          },
        },
      },
    },
    MuiInputLabel: {
      styleOverrides: {
        root: {
          color: mode === 'light' ? '#475569' : '#94a3b8',
          '&.Mui-focused': {
            color: mode === 'light' ? '#0284c7' : '#38bdf8',
          },
          '&.Mui-disabled': {
            color: mode === 'light' ? '#94a3b8' : '#64748b',
          },
        },
      },
    },
    MuiChip: {
      styleOverrides: {
        root: {
          fontWeight: 600,
        },
        outlined: {
          borderColor: mode === 'light' ? '#cbd5e1' : '#334155',
        },
      },
    },
    MuiAlert: {
      styleOverrides: {
        root: {
          borderRadius: 8,
          fontSize: '0.875rem',
        },
        standardError: {
          backgroundColor: mode === 'light' ? '#fff1f2' : 'rgba(225, 29, 72, 0.15)',
          color: mode === 'light' ? '#9f1239' : '#fecdd3',
          border: mode === 'light' ? '1px solid #fecdd3' : '1px solid rgba(225, 29, 72, 0.3)',
        },
        standardInfo: {
          backgroundColor: mode === 'light' ? '#f0f9ff' : 'rgba(2, 132, 199, 0.15)',
          color: mode === 'light' ? '#075985' : '#bae6fd',
          border: mode === 'light' ? '1px solid #bae6fd' : '1px solid rgba(2, 132, 199, 0.3)',
        },
        standardSuccess: {
          backgroundColor: mode === 'light' ? '#f0fdf4' : 'rgba(16, 185, 129, 0.15)',
          color: mode === 'light' ? '#166534' : '#a7f3d0',
          border: mode === 'light' ? '1px solid #a7f3d0' : '1px solid rgba(16, 185, 129, 0.3)',
        },
        standardWarning: {
          backgroundColor: mode === 'light' ? '#fffbeb' : 'rgba(217, 119, 6, 0.15)',
          color: mode === 'light' ? '#92400e' : '#fde68a',
          border: mode === 'light' ? '1px solid #fde68a' : '1px solid rgba(217, 119, 6, 0.3)',
        },
      },
    },
  },
});
