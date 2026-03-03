"""
Estilos CSS — Material Design 3 Expressive + Glassmorphism
"""

import streamlit as st

GOOGLE_FONTS_CSS = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
<link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Outlined:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200" rel="stylesheet">
<link href="https://fonts.googleapis.com/css2?family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@20..48,100..700,0..1,-50..200" rel="stylesheet">
"""

MATERIAL_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Montserrat:wght@300;400;500;600;700;800&display=swap');

/* ═══════════════════════════════════════════════
   MD3 Expressive Dark + Glassmorphism Tokens
   ═══════════════════════════════════════════════ */
:root {
    --md-primary: #D0BCFF;
    --md-on-primary: #381E72;
    --md-primary-container: #4F378B;
    --md-on-primary-container: #EADDFF;
    --md-secondary: #CCC2DC;
    --md-on-secondary: #332D41;
    --md-secondary-container: #4A4458;
    --md-on-secondary-container: #E8DEF8;
    --md-tertiary: #EFB8C8;
    --md-tertiary-container: #633B48;
    --md-surface: #141218;
    --md-surface-dim: #141218;
    --md-surface-bright: #3B383E;
    --md-surface-container-lowest: #0F0D13;
    --md-surface-container-low: #1D1B20;
    --md-surface-container: #211F26;
    --md-surface-container-high: #2B2930;
    --md-surface-container-highest: #36343B;
    --md-on-surface: #E6E0E9;
    --md-on-surface-variant: #CAC4D0;
    --md-outline: #938F99;
    --md-outline-variant: #49454F;

    --md-green: #7EDB5A;
    --md-green-container: #1E3A12;
    --md-red: #FFB4AB;
    --md-red-container: #93000A;
    --md-orange: #FFDEA6;
    --md-orange-container: #5C4200;

    --glass-bg: rgba(33,31,38,0.60);
    --glass-bg-strong: rgba(43,41,48,0.75);
    --glass-border: rgba(147,143,153,0.15);
    --glass-blur: 20px;
    --glass-shadow: 0 8px 32px rgba(0,0,0,0.25);

    --shape-xs: 4px;
    --shape-sm: 8px;
    --shape-md: 12px;
    --shape-lg: 16px;
    --shape-xl: 28px;

    --elevation-1: 0 1px 3px 1px rgba(0,0,0,0.25), 0 1px 2px rgba(0,0,0,0.35);
    --elevation-2: 0 2px 6px 2px rgba(0,0,0,0.25), 0 1px 2px rgba(0,0,0,0.30);
    --elevation-3: 0 4px 8px 3px rgba(0,0,0,0.25), 0 1px 3px rgba(0,0,0,0.35);
}

/* ═══════════════════════════════════════════════
   Base
   ═══════════════════════════════════════════════ */
*, *::before, *::after {
    font-family: 'Montserrat', sans-serif !important;
}

.material-symbols-rounded,
[data-testid="stIconMaterial"],
[data-testid="stIcon"] span {
    font-family: 'Material Symbols Rounded' !important;
}

.stApp {
    background:
        radial-gradient(ellipse at 10% 90%, rgba(79,55,139,0.18) 0%, transparent 55%),
        radial-gradient(ellipse at 90% 10%, rgba(99,59,72,0.12) 0%, transparent 55%),
        radial-gradient(ellipse at 50% 50%, rgba(74,68,88,0.08) 0%, transparent 70%),
        var(--md-surface);
    background-attachment: fixed;
    color: var(--md-on-surface);
}

/* ═══════════════════════════════════════════════
   App Shell — Dark Glassmorphism
   ═══════════════════════════════════════════════ */
header[data-testid="stHeader"] {
    background: rgba(20,18,24,0.70) !important;
    backdrop-filter: blur(24px) saturate(1.3);
    -webkit-backdrop-filter: blur(24px) saturate(1.3);
    border-bottom: 1px solid rgba(73,69,79,0.30);
}

[data-testid="stSidebar"] {
    background: rgba(29,27,32,0.80) !important;
    backdrop-filter: blur(24px) saturate(1.2);
    -webkit-backdrop-filter: blur(24px) saturate(1.2);
    border-right: 1px solid rgba(73,69,79,0.30);
}

[data-testid="stSidebar"] > div:first-child {
    background: transparent !important;
}

.block-container {
    background: transparent;
    padding: 1.5rem 2rem;
    max-width: 1200px;
}

section.main {
    background: transparent;
}

/* ═══════════════════════════════════════════════
   Typography
   ═══════════════════════════════════════════════ */
h1 {
    color: var(--md-primary);
    font-weight: 800;
    font-size: 2rem;
    letter-spacing: -0.5px;
    margin-bottom: 1rem;
}

h2 {
    color: var(--md-primary);
    font-weight: 700;
    font-size: 1.5rem;
    margin-top: 1.5rem;
    margin-bottom: 0.75rem;
}

h3 {
    color: var(--md-on-surface);
    font-weight: 600;
    font-size: 1.15rem;
    margin-top: 1rem;
    margin-bottom: 0.5rem;
}

p, span, div, li {
    color: var(--md-on-surface);
}

/* ═══════════════════════════════════════════════
   Loading Skeleton Animation
   ═══════════════════════════════════════════════ */
@keyframes skeleton-shimmer {
    0% { background-position: -200% 0; }
    100% { background-position: 200% 0; }
}

.loading-skeleton {
    background: linear-gradient(
        90deg,
        var(--md-surface-container) 25%,
        var(--md-surface-container-high) 50%,
        var(--md-surface-container) 75%
    );
    background-size: 200% 100%;
    animation: skeleton-shimmer 1.5s ease-in-out infinite;
    border-radius: var(--shape-md);
}

.loading-spinner {
    display: inline-block;
    width: 40px;
    height: 40px;
    border: 3px solid var(--md-surface-container-high);
    border-top-color: var(--md-primary);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
}

@keyframes spin {
    to { transform: rotate(360deg); }
}

.loading-overlay {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 1rem;
    padding: 2rem;
    min-height: 200px;
}

@media (prefers-reduced-motion: reduce) {
    .loading-skeleton { animation: none; }
    .loading-spinner { animation: none; }
}

/* ═══════════════════════════════════════════════
   Basketball Loading Animation
   ═══════════════════════════════════════════════ */
.basketball-loader {
    width: 60px;
    height: 60px;
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
}

.basketball {
    width: 50px;
    height: 50px;
    background: linear-gradient(135deg, #ff6b35 0%, #d4541e 50%, #ff6b35 100%);
    border-radius: 50%;
    position: relative;
    animation: basketball-bounce 1s ease-in-out infinite;
    box-shadow: 
        inset -5px -5px 15px rgba(0,0,0,0.3),
        0 5px 15px rgba(0,0,0,0.3);
}

.basketball-lines {
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
}

.basketball-lines::before {
    content: '';
    position: absolute;
    top: 50%;
    left: 5%;
    right: 5%;
    height: 2px;
    background: rgba(0,0,0,0.5);
    transform: translateY(-50%);
}

.basketball-lines::after {
    content: '';
    position: absolute;
    left: 50%;
    top: 5%;
    bottom: 5%;
    width: 2px;
    background: rgba(0,0,0,0.5);
    transform: translateX(-50%);
    border-radius: 2px;
}

@keyframes basketball-bounce {
    0%, 100% { 
        transform: translateY(0) rotate(0deg) scale(1);
    }
    25% { 
        transform: translateY(-15px) rotate(90deg) scale(1.05);
    }
    50% { 
        transform: translateY(0) rotate(180deg) scale(1);
    }
    75% { 
        transform: translateY(-15px) rotate(270deg) scale(1.05);
    }
    100% { 
        transform: translateY(0) rotate(360deg) scale(1);
    }
}

.loading-message {
    color: var(--md-on-surface-variant);
    font-size: 0.95rem;
    font-weight: 500;
    animation: pulse-text 2s ease-in-out infinite;
}

@keyframes pulse-text {
    0%, 100% { opacity: 0.7; }
    50% { opacity: 1; }
}

.loading-bar-container {
    width: 200px;
    height: 4px;
    background: var(--md-surface-container-high);
    border-radius: 2px;
    overflow: hidden;
    margin-top: 0.5rem;
}

.loading-bar {
    height: 100%;
    width: 30%;
    background: linear-gradient(90deg, var(--md-primary), var(--md-tertiary));
    border-radius: 2px;
    animation: progress-slide 1.5s ease-in-out infinite;
}

@keyframes progress-slide {
    0% { transform: translateX(-100%); }
    100% { transform: translateX(400%); }
}

/* Mini loading spinner */
.loading-mini {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 4px 8px;
    font-size: 0.8rem;
    color: var(--md-on-surface-variant);
}

.loading-mini-spinner {
    width: 16px;
    height: 16px;
    border: 2px solid var(--md-surface-container-high);
    border-top-color: var(--md-primary);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
}

@media (prefers-reduced-motion: reduce) {
    .basketball { animation: none; }
    .loading-message { animation: none; }
    .loading-bar { animation: none; }
    .loading-mini-spinner { animation: none; }
}

/* ═══════════════════════════════════════════════
   Material Symbols
   ═══════════════════════════════════════════════ */
.material-symbols-outlined {
    font-family: 'Material Symbols Outlined' !important;
    font-weight: normal;
    font-style: normal;
    font-size: 1.2em;
    line-height: 1;
    letter-spacing: normal;
    text-transform: none;
    display: inline-block;
    white-space: nowrap;
    word-wrap: normal;
    direction: ltr;
    vertical-align: middle;
    -webkit-font-smoothing: antialiased;
    margin-right: 0.3rem;
}

h3 .material-symbols-outlined {
    font-size: 1.3rem;
    color: var(--md-primary);
}

h2 .material-symbols-outlined {
    font-size: 1.6rem;
    color: var(--md-primary);
}

/* ═══════════════════════════════════════════════
   Tabs — MD3 underline dark
   ═══════════════════════════════════════════════ */
.stTabs [data-baseweb="tab-list"] {
    gap: 0;
    background: transparent;
    border-bottom: 2px solid var(--md-outline-variant);
    padding: 0;
    border-radius: 0;
}

.stTabs [data-baseweb="tab"] {
    padding: 0.75rem 1.5rem;
    font-weight: 500;
    font-size: 0.875rem;
    color: var(--md-on-surface-variant);
    background: transparent;
    border: none;
    border-bottom: 3px solid transparent;
    border-radius: 0;
    transition: all 0.25s cubic-bezier(0.2, 0, 0, 1);
    letter-spacing: 0.3px;
}

.stTabs [data-baseweb="tab"]:hover {
    color: var(--md-primary);
    background: rgba(208,188,255,0.06);
}

.stTabs [aria-selected="true"] {
    background: transparent !important;
    color: var(--md-primary) !important;
    font-weight: 600;
    border-bottom: 3px solid var(--md-primary) !important;
}

/* ═══════════════════════════════════════════════
   Buttons — MD3 filled tonal dark
   ═══════════════════════════════════════════════ */
.stButton > button {
    background: var(--md-secondary-container);
    color: var(--md-on-secondary-container);
    border: none;
    border-radius: 20px;
    padding: 0.6rem 1.5rem;
    font-weight: 600;
    font-size: 0.85rem;
    letter-spacing: 0.3px;
    box-shadow: none;
    transition: all 0.25s cubic-bezier(0.2, 0, 0, 1);
}

.stButton > button:hover {
    background: var(--md-primary-container);
    color: var(--md-on-primary-container);
    box-shadow: var(--elevation-1);
}

.stButton > button:active {
    transform: scale(0.97);
}

/* ═══════════════════════════════════════════════
   Metrics
   ═══════════════════════════════════════════════ */
[data-testid="stMetricValue"] {
    font-size: 1.6rem;
    font-weight: 700;
    color: var(--md-primary);
}

[data-testid="stMetricLabel"] {
    color: var(--md-on-surface-variant);
    font-size: 0.8rem;
    font-weight: 500;
}

[data-testid="stMetricDelta"] {
    font-size: 0.75rem;
}

/* ═══════════════════════════════════════════════
   Glass Card
   ═══════════════════════════════════════════════ */
.glass-card {
    background: var(--glass-bg);
    backdrop-filter: blur(var(--glass-blur));
    -webkit-backdrop-filter: blur(var(--glass-blur));
    border: 1px solid var(--glass-border);
    border-radius: var(--shape-xl);
    padding: 1.5rem;
    box-shadow: var(--glass-shadow);
    transition: all 0.3s cubic-bezier(0.2, 0, 0, 1);
}

.glass-card:hover {
    box-shadow: var(--elevation-2);
    transform: translateY(-1px);
}

/* ═══════════════════════════════════════════════
   Material Card
   ═══════════════════════════════════════════════ */
.material-card {
    background: var(--glass-bg-strong);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--glass-border);
    border-radius: var(--shape-lg);
    padding: 1.25rem;
    margin-bottom: 1rem;
    box-shadow: var(--glass-shadow);
    transition: all 0.25s cubic-bezier(0.2, 0, 0, 1);
}

.material-card:hover {
    box-shadow: var(--elevation-2);
}

/* ═══════════════════════════════════════════════
   Stat Cards (bento grid)
   ═══════════════════════════════════════════════ */
.md-stat-card {
    background: var(--glass-bg-strong);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--glass-border);
    border-radius: var(--shape-lg);
    padding: 1rem;
    text-align: center;
    box-shadow: var(--glass-shadow);
    transition: all 0.25s cubic-bezier(0.2, 0, 0, 1);
}

.md-stat-card:hover {
    box-shadow: var(--elevation-2);
    transform: translateY(-1px);
}

.md-stat-card .stat-label {
    color: var(--md-on-surface-variant);
    font-size: 0.65rem;
    margin-bottom: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 1.2px;
    font-weight: 600;
}

.md-stat-card .team-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 0.3rem 0.4rem;
    border-radius: var(--shape-sm);
}

.md-stat-card .team-row + .team-row {
    margin-top: 0.2rem;
    border-top: 1px solid rgba(73,69,79,0.3);
    padding-top: 0.35rem;
}

.md-stat-card .team-tag {
    font-size: 0.6rem;
    color: var(--md-on-surface-variant);
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

.md-stat-card .stat-value {
    font-size: 1.05rem;
    font-weight: 700;
    line-height: 1.3;
}

.md-stat-card .stat-value.positive { color: var(--md-green); }
.md-stat-card .stat-value.negative { color: var(--md-red); }
.md-stat-card .stat-value.neutral  { color: var(--md-primary); }

/* ═══════════════════════════════════════════════
   Probability Bar
   ═══════════════════════════════════════════════ */
.md-prob-bar {
    background: var(--glass-bg-strong);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--glass-border);
    border-radius: var(--shape-lg);
    padding: 1rem;
    margin: 0.75rem 0;
    box-shadow: var(--glass-shadow);
}

.md-prob-bar .bar-labels {
    display: flex;
    justify-content: space-between;
    margin-bottom: 0.5rem;
    font-size: 0.8rem;
    color: var(--md-on-surface);
    font-weight: 600;
}

.md-prob-bar .bar-track {
    display: flex;
    height: 44px;
    border-radius: 22px;
    overflow: hidden;
    background: var(--md-surface-container-high);
}

.md-prob-bar .bar-fill-a {
    background: linear-gradient(135deg, #D0BCFF 0%, #9A82DB 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    color: #1D1B20;
    font-weight: 700;
    font-size: 0.95rem;
    min-width: 48px;
    transition: width 0.5s cubic-bezier(0.2, 0, 0, 1);
}

.md-prob-bar .bar-fill-b {
    background: linear-gradient(135deg, #EFB8C8 0%, #B58392 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    color: #1D1B20;
    font-weight: 700;
    font-size: 0.95rem;
    min-width: 48px;
    transition: width 0.5s cubic-bezier(0.2, 0, 0, 1);
}

/* ═══════════════════════════════════════════════
   Hero Header
   ═══════════════════════════════════════════════ */
.hero-header {
    background: var(--glass-bg);
    backdrop-filter: blur(var(--glass-blur));
    -webkit-backdrop-filter: blur(var(--glass-blur));
    border: 1px solid var(--glass-border);
    border-radius: var(--shape-xl);
    padding: 2rem 2.5rem;
    text-align: center;
    margin-bottom: 1.5rem;
    box-shadow: var(--glass-shadow);
}

.hero-header .hero-teams {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1.25rem;
    flex-wrap: wrap;
}

.hero-header .hero-team {
    font-size: 1.75rem;
    font-weight: 800;
    color: var(--md-primary);
    letter-spacing: -0.5px;
}

.hero-header .hero-vs {
    font-size: 0.8rem;
    font-weight: 600;
    color: var(--md-on-surface-variant);
    padding: 0.3rem 1rem;
    border-radius: 20px;
    background: var(--md-surface-container-high);
    letter-spacing: 2px;
    text-transform: uppercase;
}

.hero-header .hero-subtitle {
    color: var(--md-on-surface-variant);
    font-size: 0.75rem;
    margin-top: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 2.5px;
    font-weight: 500;
}

/* ═══════════════════════════════════════════════
   Prediction Cards
   ═══════════════════════════════════════════════ */
.prediction-card {
    background: var(--glass-bg-strong);
    backdrop-filter: blur(var(--glass-blur));
    -webkit-backdrop-filter: blur(var(--glass-blur));
    border: 2px solid var(--glass-border);
    border-radius: var(--shape-xl);
    padding: 1.5rem;
    text-align: center;
    box-shadow: var(--glass-shadow);
    transition: all 0.3s cubic-bezier(0.2, 0, 0, 1);
}

.prediction-card.favorite {
    border-color: rgba(126,219,90,0.30);
    background: rgba(30,58,18,0.40);
    backdrop-filter: blur(var(--glass-blur));
}

.prediction-card .elo-badge {
    color: var(--md-on-surface-variant);
    font-size: 0.75rem;
    margin-top: 0.5rem;
    font-weight: 500;
}

/* ═══════════════════════════════════════════════
   Alerts
   ═══════════════════════════════════════════════ */
.stAlert, [data-testid="stAlert"] {
    border-radius: var(--shape-md) !important;
    backdrop-filter: blur(8px);
}

/* ═══════════════════════════════════════════════
   DataFrames
   ═══════════════════════════════════════════════ */
.stDataFrame, [data-testid="stDataFrame"] {
    border-radius: var(--shape-md);
    overflow: hidden;
}

.dataframe {
    background: var(--glass-bg-strong);
    border: 1px solid var(--md-outline-variant);
    border-radius: var(--shape-md);
}

.dataframe th {
    background: var(--md-primary-container);
    color: var(--md-on-primary-container);
    font-weight: 600;
    padding: 0.75rem;
    font-size: 0.8rem;
}

.dataframe td {
    padding: 0.5rem 0.75rem;
    color: var(--md-on-surface);
    border-bottom: 1px solid var(--md-outline-variant);
}

/* ═══════════════════════════════════════════════
   Expanders
   ═══════════════════════════════════════════════ */
.streamlit-expanderHeader, details summary {
    background: var(--md-surface-container) !important;
    color: var(--md-on-surface) !important;
    border-radius: var(--shape-md) !important;
    font-weight: 500;
}

/* ═══════════════════════════════════════════════
   Form elements — high contrast labels
   ═══════════════════════════════════════════════ */
.stSelectbox label,
.stMultiSelect label {
    color: var(--md-on-surface) !important;
    font-weight: 600;
    font-size: 0.85rem;
}

[data-testid="stSidebar"] .stSelectbox label {
    color: var(--md-primary) !important;
    font-weight: 700;
    font-size: 0.9rem;
}

/* ═══════════════════════════════════════════════
   Dividers
   ═══════════════════════════════════════════════ */
hr {
    border: none;
    border-top: 1px solid var(--md-outline-variant);
    margin: 1.25rem 0;
}

/* ═══════════════════════════════════════════════
   Scrollbar
   ═══════════════════════════════════════════════ */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--md-outline-variant); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--md-outline); }

/* ═══════════════════════════════════════════════
   Badges
   ═══════════════════════════════════════════════ */
.material-badge {
    display: inline-flex;
    align-items: center;
    padding: 0.2rem 0.75rem;
    border-radius: 20px;
    font-size: 0.7rem;
    font-weight: 600;
}

.badge-positive {
    background: var(--md-green-container);
    color: var(--md-green);
}

.badge-negative {
    background: var(--md-red-container);
    color: var(--md-red);
}

.badge-neutral {
    background: var(--md-primary-container);
    color: var(--md-on-primary-container);
}

/* ═══════════════════════════════════════════════
   Sidebar refinements
   ═══════════════════════════════════════════════ */
[data-testid="stSidebar"] hr {
    border-top: 1px solid rgba(73,69,79,0.30);
    margin: 0.75rem 0;
}

[data-testid="stSidebar"] .stButton > button {
    border-radius: var(--shape-md);
    font-size: 0.8rem;
    padding: 0.5rem 1rem;
}

/* ═══════════════════════════════════════════════
   API Status Indicator
   ═══════════════════════════════════════════════ */
.api-status {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 0.4rem 0;
}

.api-status .status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
    flex-shrink: 0;
    box-shadow: 0 0 0 2px rgba(0,0,0,0.3);
}

.api-status .status-text {
    font-size: 0.75rem;
    color: var(--md-on-surface-variant);
    font-weight: 500;
    letter-spacing: 0.2px;
}

/* ═══════════════════════════════════════════════
   Sidebar Navigation Radio
   ═══════════════════════════════════════════════ */
[data-testid="stSidebar"] [data-testid="stRadio"] > div > div {
    gap: 2px !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    padding: 0.55rem 0.85rem !important;
    border-radius: var(--shape-md) !important;
    transition: background 0.2s cubic-bezier(0.2, 0, 0, 1);
    font-size: 0.85rem !important;
    color: var(--md-on-surface) !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background: rgba(208,188,255,0.10);
}

/* ═══════════════════════════════════════════════
   Game Card (Today's Games)
   ═══════════════════════════════════════════════ */
.game-card {
    background: var(--glass-bg-strong);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--glass-border);
    border-radius: var(--shape-lg);
    padding: 1.25rem;
    text-align: center;
    box-shadow: var(--glass-shadow);
    transition: all 0.25s cubic-bezier(0.2, 0, 0, 1);
}

.game-card:hover {
    box-shadow: var(--elevation-2);
    transform: translateY(-2px);
}

.game-card .game-status {
    font-size: 0.65rem;
    color: var(--md-on-surface-variant);
    text-transform: uppercase;
    letter-spacing: 1.2px;
    margin-bottom: 0.75rem;
    font-weight: 600;
}

.game-card .game-teams {
    font-size: 1.2rem;
    font-weight: 700;
    color: var(--md-primary);
}

.game-card .game-at {
    font-size: 0.8rem;
    color: var(--md-on-surface-variant);
    font-weight: 400;
    margin: 0 0.4rem;
}

.game-card .game-score {
    font-size: 1.5rem;
    font-weight: 800;
    color: var(--md-on-surface);
    margin: 0.5rem 0;
    letter-spacing: 1px;
}

.game-card .game-score .score-sep {
    color: var(--md-outline);
    margin: 0 0.35rem;
    font-weight: 300;
}

/* ═══════════════════════════════════════════════
   Game Status Badges
   ═══════════════════════════════════════════════ */
.game-badge {
    display: inline-block;
    padding: 0.15rem 0.6rem;
    border-radius: 20px;
    font-size: 0.6rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
}

.game-badge--live {
    background: var(--md-red-container);
    color: var(--md-red);
    animation: pulse-live 2s infinite;
}

@keyframes pulse-live {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.6; }
}

.game-badge--final {
    background: var(--md-green-container);
    color: var(--md-green);
}

.game-badge--pre {
    background: var(--md-surface-container-high);
    color: var(--md-on-surface-variant);
}

/* ═══════════════════════════════════════════════
   Top 3 Podium (Rankings)
   ═══════════════════════════════════════════════ */
.podium-card {
    background: var(--glass-bg-strong);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid var(--glass-border);
    border-radius: var(--shape-xl);
    padding: 1.25rem 1rem;
    text-align: center;
    box-shadow: var(--glass-shadow);
    transition: all 0.25s cubic-bezier(0.2, 0, 0, 1);
}

.podium-card:hover {
    box-shadow: var(--elevation-2);
    transform: translateY(-2px);
}

.podium-card--first {
    border: 2px solid rgba(255, 215, 0, 0.30);
    background: linear-gradient(
        180deg,
        rgba(255, 215, 0, 0.08) 0%,
        var(--glass-bg-strong) 100%
    );
}

.podium-rank {
    font-size: 1.75rem;
    margin-bottom: 0.35rem;
    line-height: 1;
}

.podium-team {
    font-weight: 700;
    color: var(--md-primary);
    font-size: 0.85rem;
    margin-bottom: 0.35rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.podium-elo {
    font-size: 1.5rem;
    font-weight: 800;
    color: var(--md-on-surface);
    margin-bottom: 0.15rem;
    font-family: 'Montserrat', sans-serif;
}

.podium-record {
    font-size: 0.7rem;
    color: var(--md-on-surface-variant);
    font-weight: 500;
    letter-spacing: 0.5px;
}
</style>
"""


def mi(icon_name):
    """Retorna HTML inline para un icono de Material Symbols Outlined."""
    return f'<span class="material-symbols-outlined">{icon_name}</span>'


def get_theme():
    """Obtiene el tema seleccionado por el usuario."""
    if "theme" not in st.session_state:
        st.session_state.theme = "light"
    return st.session_state.theme


def set_theme(theme):
    """Establece el tema de la aplicación."""
    st.session_state.theme = theme


def apply_custom_styles():
    """Aplica los estilos MD3 Expressive + Glassmorphism."""
    st.markdown(GOOGLE_FONTS_CSS, unsafe_allow_html=True)
    st.markdown(MATERIAL_CSS, unsafe_allow_html=True)


def get_material_icon(icon_name):
    """Retorna el HTML de un icono de Material Symbols Outlined."""
    icon_map = {
        "analytics": "bar_chart",
        "refresh": "sync",
        "sports_basketball": "sports_basketball",
        "compare_arrows": "compare_arrows",
        "check_circle": "check_circle",
        "warning": "warning",
        "trending_up": "trending_up",
        "gps_fixed": "gps_fixed",
        "calendar_today": "calendar_month",
        "update": "sync",
        "check": "check",
        "error": "close",
        "star": "star",
        "schedule": "schedule",
        "history": "history",
        "info": "info",
        "settings": "settings",
        "help": "help",
    }
    resolved = icon_map.get(icon_name, icon_name)
    return mi(resolved)
