---
name: "Aervana Environmental Luxury"
description: "Calm, high-clarity environmental intelligence design system pairing Deep Forest Green, Warm Ivory, and clinical AQI severity semantics with Plus Jakarta Sans and Inter."
---

## Overview

Aervana is an AI-powered smart air quality and sustainable lifestyle companion designed for families navigating urban air pollution and seasonal smog. The visual language blends minimalist luxury SaaS clarity (inspired by Apple Health, Linear, and Stripe) with warm, grounded environmental calm.

Interfaces prioritize generous whitespace, crisp typographic hierarchy, and unambiguous environmental status communication. Never use decorative clutter, heavy drop shadows, neon glows, or generic green for non-safe pollution states.

## Colors

The palette anchors on **Midnight Indigo** (`#1B2A4A`) and **Atmospheric Ocean** (`#256292`) over **Warm Sandstone** (`#F3F0EA`) and **Warm Alabaster** (`#FEFCF9`) surfaces, with **Charcoal** (`#191B22`) typography and **Stone Border** (`#E5E2DC`) hairline dividers.

Environmental severity colors are strictly semantic and must never be used decoratively:
- **Good / Safe**: `emerald` (`#256292`) paired with `soft-mint` (`#E8F2FF`)
- **Moderate**: `soft-amber` (`#E9AA4A`)
- **Unhealthy for Sensitive Groups**: `warning-orange` (`#E57B43`)
- **Unhealthy / Critical**: `critical-red` (`#D9534F`)
- **Informational / Weather**: `information-blue` (`#5A7B96`)

Always pair status colors with explicit text labels, numeric units, and icons so status is never communicated by color alone.

```yaml
colors:
  deep-forest-green: "#1B2A4A"
  emerald: "#256292"
  sage-green: "#8EAFCD"
  soft-mint: "#E8F2FF"
  warm-ivory: "#F3F0EA"
  pure-white: "#FEFCF9"
  charcoal: "#191B22"
  muted-grey: "#5C5E66"
  light-border: "#E5E2DC"
  soft-amber: "#E9AA4A"
  warning-orange: "#E57B43"
  critical-red: "#D9534F"
  information-blue: "#5A7B96"

  primary: "#1B2A4A"
  on-primary: "#FFFFFF"
  primary-container: "#E8F2FF"
  on-primary-container: "#0A1A3A"

  secondary: "#256292"
  on-secondary: "#FFFFFF"
  secondary-container: "#CEE5FF"
  on-secondary-container: "#001D33"

  tertiary: "#8EAFCD"
  on-tertiary: "#0A1A3A"
  tertiary-container: "#CBE6FF"
  on-tertiary-container: "#001E30"

  surface: "#F3F0EA"
  surface-container-lowest: "#FEFCF9"
  surface-container-low: "#EBE7DF"
  surface-container: "#E8F2FF"
  surface-container-high: "#E1DDD4"
  on-surface: "#191B22"
  on-surface-variant: "#45464E"

  outline: "#75777F"
  outline-variant: "#E5E2DC"

  error: "#BA1A1A"
  on-error: "#FFFFFF"
  error-container: "#FFDAD6"
  on-error-container: "#410002"
```

## Typography

Aervana pairs **Plus Jakarta Sans** for editorial headings and key environmental figures with **Inter** for interface controls, body copy, and dense data labels. **JetBrains Mono** is used for timestamps, station IDs, and tabular telemetry figures. All numeric metrics carry `tabular-nums`.

```yaml
typography:
  display-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 48px
    fontWeight: 700
    lineHeight: 56px
    letterSpacing: -1px
  display-lg-mobile:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 40px
    letterSpacing: -0.5px
  display-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 36px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.75px
  display-md-mobile:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.5px
  headline-lg:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 36px
    letterSpacing: -0.5px
  headline-md:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.25px
  headline-sm:
    fontFamily: "Plus Jakarta Sans"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.15px
  title-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
  title-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
  body-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
  body-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.25px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
  mono-sm:
    fontFamily: "JetBrains Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
```

## Layout & Spacing

Aervana uses a responsive 12-column fluid grid on desktop (max-width `1360px` inside the app shell, `1200px` on landing marketing sections) with a persistent `260px` left sidebar at `lg:` (1024px+), collapsible compact navigation on tablet (`768px–1023px`), and a single-column stacked layout with a sticky top header and sticky bottom navigation bar on mobile (`320px–767px`).

Spacing follows an 8px base rhythm with 4px micro-steps.

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 12px
  lg: 16px
  xl: 24px
  2xl: 32px
  section: 48px
```

## Elevation & Depth

Depth is achieved primarily through **tonal surface layering** (`surface` Warm Ivory `#F7F8F4` canvas behind `surface-container-lowest` Pure White `#FFFFFF` cards) paired with crisp `1px` `outline-variant` (`#E6EAE6`) hairline borders. Ambient shadows are ultra-subtle (`0 1px 3px rgba(18, 60, 50, 0.04)`) and reserved for elevated cards, dropdowns, and sticky headers. Excessive glassmorphism is avoided; subtle translucency (`bg-surface-container-lowest/90`) is used only on sticky navigation chrome.

## Shapes

Corners are refined and architectural—never overly pill-heavy on large containers. Cards use `16px` (`lg`) or `12px` (`md`), inputs and buttons use `10px` (`DEFAULT` / `md`), and status pills/avatars use `full`.

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 12px
  lg: 16px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

Motion is calm, deliberate, and restrained. Interactive controls respond immediately (`120ms` ease-out); panel transitions and drawer reveals decelerate smoothly (`220ms`). No decorative looping animations or pulsing dots.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone**: Calm, trustworthy, human-centered, and clear. Never alarmist, overly technical, or jargon-heavy.
- **Capitalisation**: Sentence case for headings, labels, and actions; Title Case only for brand and proper navigation titles.
- **Data Transparency**: Always label illustrative sample data clearly (e.g., `Sample environmental data`, `US EPA AQI standard`, `Estimated CO₂ avoided`), include measurement units (`µg/m³`, `°C`, `km/h`, `kg CO₂`), and show timestamps.
- **Action Labels**: Specific verb-first phrases (`Compare travel options`, `Mark as completed`, `Ask AI assistant`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
- **Typography** → `@components/typography.html` — `typography-display`, `typography-body`, `typography-label`
