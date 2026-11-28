import React from 'react';
import { Outlet } from 'react-router-dom';
import { Box, Container, Paper, Typography, Avatar, IconButton, Tooltip } from '@mui/material';
import ShieldMoonIcon from '@mui/icons-material/ShieldMoon';
import Brightness4Icon from '@mui/icons-material/Brightness4';
import Brightness7Icon from '@mui/icons-material/Brightness7';
import { useThemeContext } from '../contexts/ThemeContext';

export const AuthLayout = () => {
  const { mode, toggleTheme } = useThemeContext();

  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        background: mode === 'light'
          ? 'linear-gradient(135deg, #0f172a 0%, #0284c7 100%)'
          : 'linear-gradient(135deg, #050811 0%, #0c4a6e 100%)',
        p: 2,
        position: 'relative',
      }}
    >
      {/* Top right theme toggle */}
      <Box sx={{ position: 'absolute', top: 16, right: 16 }}>
        <Tooltip title={mode === 'dark' ? 'Switch to Light Theme' : 'Switch to Dark Theme'}>
          <IconButton
            onClick={toggleTheme}
            sx={{
              bgcolor: 'rgba(255, 255, 255, 0.15)',
              color: 'white',
              backdropFilter: 'blur(4px)',
              '&:hover': { bgcolor: 'rgba(255, 255, 255, 0.25)' },
            }}
          >
            {mode === 'dark' ? <Brightness7Icon color="warning" /> : <Brightness4Icon />}
          </IconButton>
        </Tooltip>
      </Box>

      <Container maxWidth="sm">
        <Paper
          elevation={12}
          sx={{
            p: { xs: 3, sm: 4 },
            borderRadius: 3,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            bgcolor: 'background.paper',
            border: '1px solid',
            borderColor: 'divider',
            maxWidth: 520,
            width: '100%',
            mx: 'auto'
          }}
        >
          <Avatar sx={{ m: 1, bgcolor: 'primary.main', width: 56, height: 56 }}>
            <ShieldMoonIcon fontSize="large" />
          </Avatar>
          <Typography variant="h4" fontWeight="700" color="primary" gutterBottom>
            SPHINX
          </Typography>
          <Typography variant="body2" color="text.secondary" align="center" sx={{ mb: 3 }}>
            Secure Patient Healthcare Information Platform
          </Typography>
          <Outlet />
        </Paper>
      </Container>
    </Box>
  );
};
