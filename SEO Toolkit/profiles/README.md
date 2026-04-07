# Toolkit Profiles

Each JSON file in this directory defines a **tenant profile** — brand identity, locale, and contact details that the SEO Toolkit uses at build time.

## Creating a new profile

1. Copy `generic.json` to `<your-profile-name>.json`.
2. Fill in every field with your brand's values.
3. Set `SEO_TOOLKIT_PROFILE=<your-profile-name>` in your `.env`.
4. Run `npm run bootstrap:portable` to regenerate the site and systemd units.

## Fields

| Key | Description |
|-----|-------------|
| `siteOrigin` | Full canonical origin, e.g. `https://www.example.com` |
| `brandName` | Display name used in titles, meta, and structured data |
| `brandDescriptor` | Short phrase describing the brand's services |
| `brandFocusAreas` | Comma-separated focus areas for content generation |
| `brandLogoPath` | Path to logo image (relative to site root) |
| `brandIconPath` | Path to icon/favicon (relative to site root) |
| `contactEmail` | Public contact email |
| `contactPhone` | Public contact phone |
| `officeAddressLine1` | First line of office address |
| `officeAddressLine2` | Second line (city, state, postal, country) |
| `primaryCity` | Primary city name |
| `regionName` | State/province |
| `postalCode` | Postal/ZIP code |
| `countryCode` | ISO 3166-1 alpha-2 country code |
| `countryName` | Full country name |
| `serviceArea` | Human-readable service area description |
| `foundedYear` | Year the organization was founded |
| `domainRegisteredOn` | ISO date of domain registration |
| `primaryHreflang` | Primary hreflang tag (e.g. `en-US`, `en-IN`) |
| `contentLanguage` | Content-Language header value |
| `organizationSchemaType` | Schema.org type (e.g. `ProfessionalService`, `AccountingService`) |
| `displayTimeZone` | IANA timezone (e.g. `UTC`, `Asia/Kolkata`) |
| `literalReplacements` | Array of `[source, target]` pairs for tenant text replacement. Use `{{VAR_NAME}}` placeholders that resolve at runtime. |

## How profiles load

1. `tenant-config.js` reads `SEO_TOOLKIT_PROFILE` from env (default: `generic`).
2. It looks for `profiles/<name>.json` in the toolkit root.
3. If the JSON file exists, it is loaded as profile defaults.
4. If not found, it falls back to a hardcoded generic profile.
5. Every field can still be overridden by its corresponding `SEO_TOOLKIT_*` env var.
