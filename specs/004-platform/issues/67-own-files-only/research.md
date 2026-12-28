# Trace Brief: The dashboard asks no other website for anything

**Spec**: issue 67, P-127 | **Traced at commit**: `0c48760` (`59-app-analysts`) | **Date**: 2026-12-29
**Citation check**: passed on 2026-12-29

## Scope traced
- What the browser loads for each page of the dashboard, and which rules the pages bring. Not traced: the engine and the auditor, which have no pages.

## Entry points
- Every page goes through the proxy, except addresses under `/api`, Next.js's own files and addresses that end like a picture (`auditor/dashboard/proxy.ts:18-21`)
- One rule of headers for every path (`auditor/dashboard/next.config.ts:7-10`)

## Behaviour today
- Three places draw a grain from another website: the login (`auditor/dashboard/app/login/page.tsx:62`), the start page (`auditor/dashboard/app/(analyst)/page.tsx:92`) and "Access denied" (`auditor/dashboard/components/auth/AccessDenied.tsx:31`). The last one also stands in for the admin's pages when an analyst opens them
- The only rule on content is who may frame a page (`auditor/dashboard/next.config.ts:9`), so a browser loads whatever a page names
- The fonts come from Google while the dashboard is built, and are then files of our own (`auditor/dashboard/app/layout.tsx:2-13`). A browser never asks Google
- The globe's map is our own file (`auditor/dashboard/components/dashboard/HoloGlobe.tsx`, `globeImageUrl`). The globe's library puts a `<style>` of its own into the page while it runs, without a number
- The login page puts its own `<style>` into the page (`auditor/dashboard/app/login/page.tsx:254`), and the background's `style` stands in the HTML
- `/login` and `/invitation` are made while building (○ in the list of `next build`), all other pages for each visit
- Next.js writes scripts into each page (the page's data). It gives them a number when the request that it draws for has a `Content-Security-Policy` with one; a page made while building can't have one

## Completeness claims
- No other address in the code: `grep -rnE "https?://" auditor/dashboard/{app,components,lib}` returned the three above and nothing else
- What libraries ask for can't be seen by a search. The browser test lists it: on `0c48760`, 4 of 10 visits asked `grainy-gradients.vercel.app`, no visit asked anybody else (Firefox and Chromium)

## Not verifiable locally
- What the other website sends today. The tests stop these requests, so it wasn't asked

## Open questions
- none
