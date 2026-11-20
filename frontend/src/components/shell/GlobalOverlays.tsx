'use client';

import dynamic from 'next/dynamic';
import React, { Suspense } from 'react';
import { PWARegistration } from './PWARegistration';
import { RouteProgressBar } from './RouteProgressBar';

const CommandPalette = dynamic(
  () => import('./CommandPalette').then((mod) => mod.CommandPalette),
  { ssr: false }
);

export function GlobalOverlays() {
  return (
    <>
      <Suspense fallback={null}>
        <RouteProgressBar />
      </Suspense>
      <CommandPalette />
      <PWARegistration />
    </>
  );
}
