# Mobile Carousel & Story Section Fixes

## Changes Made - October 20, 2025

### 1. Mobile Carousel Spacing Fix
**Issue**: On mobile, the "Pure Wild Forest Honey..." heading was overlapping with the carousel navigation dots.

**Solution**:
- Added bottom margin to carousel section on mobile (3rem at 768px, 4rem at 480px)
- Adjusted carousel indicators bottom position to -60px on mobile (480px)
- Changed hero section margin-top from -80px to 0 on mobile to prevent overlap
- Added proper padding to carousel section for mobile breakpoints

**Affected Breakpoints**:
- **768px**: Added `margin-bottom: 3rem` to carousel-section
- **480px**: Added `margin-bottom: 4rem` and `bottom: -60px` to carousel-indicators
- **480px**: Changed hero margin-top to 0 (was -80px)

### 2. Mother's Journey Section Image Update
**Issue**: Needed to add the actual award photo next to the text in the "A Mother's Journey" section.

**Solution**:
- Updated image source from placeholder to `mother-award.jpg`
- Changed image styling to use `object-fit: contain` instead of `cover` for better display
- Removed the dark filter to show the image clearly
- Added background color to ensure proper contrast
- Added proper alt text: "Founder receiving recognition for Ecomom Original Honey"
- Added margin-top on mobile (2rem at 768px) to separate image from text

**Image Details**:
- File reference: `mother-award.jpg`
- This should be the award ceremony photo showing the founder receiving recognition
- Image is already within the `story-content` container as part of the grid layout
- On desktop: displays side-by-side with text (2-column grid)
- On mobile: stacks below text with proper spacing

### 3. CSS Changes Summary

#### Carousel Mobile Styles
```css
@media (max-width: 768px) {
    .carousel-section {
        padding: 8rem 2rem 4rem;
        margin-bottom: 3rem;
    }
}

@media (max-width: 480px) {
    .carousel-section {
        padding: 8rem 1rem 5rem;
        margin-bottom: 4rem;
    }
    .carousel-indicators {
        bottom: -60px;
    }
    .hero {
        margin-top: 0; /* was -80px */
    }
}
```

#### Story Section Mobile Styles
```css
@media (max-width: 768px) {
    .story-visual { 
        height: 300px; 
        margin-top: 2rem;
    }
}
```

## File Upload Required
**Action Needed**: Upload the award ceremony photo as `mother-award.jpg` to the `/root/honey/` directory.

The image shows the founder in traditional attire receiving a citation/award at what appears to be the Raj Bhavan, Tamil Nadu event.

## Testing Checklist
- [ ] Test on mobile devices (375px, 414px, 390px widths)
- [ ] Verify carousel dots are visible and not overlapping with hero text
- [ ] Confirm proper spacing between carousel and hero section
- [ ] Check that story section image displays correctly on desktop
- [ ] Verify story section image stacks properly on mobile with spacing
- [ ] Test landscape orientation on mobile devices
- [ ] Verify image loads correctly (once uploaded as mother-award.jpg)

## Browser Compatibility
All changes use standard CSS that works in:
- Chrome/Edge (all versions)
- Safari (iOS/macOS)
- Firefox
- Opera

No JavaScript changes required.
