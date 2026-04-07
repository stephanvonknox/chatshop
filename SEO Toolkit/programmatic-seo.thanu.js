const {
  buildBrandedTitle,
  buildMetaDescription,
  normalizeWhitespace,
  stripHtml,
  humanizeSlug,
} = require('./shared/seo-title-policy');
const {
  enrichProgrammaticPages,
  getTaxonomyEntry,
} = require('./pseo-governance');
const {
  BRAND_NAME,
  CONTACT,
  COUNTRY_NAME,
  OFFICE_ADDRESS,
  OFFICE_LABEL,
  PRIMARY_CITY,
  PRIMARY_LOCATION_SLUG,
  REGION_NAME,
  SERVICE_AREA,
  replaceTenantTextDeep,
} = require('./tenant-config');
const { applyGrowthOverrides } = require('./seo-growth-overrides');

const serviceHubs = replaceTenantTextDeep([
  {
    slug: 'income-tax-advisory',
    name: 'Income Tax Advisory & Representation',
    searchIntent: 'commercial',
    audience: 'Businesses, professionals, firms, companies, and promoters handling ongoing income-tax compliance or notices.',
    intro: `${BRAND_NAME} helps businesses and decision-makers handle filings, scrutiny support, planning, and representation with a commercially grounded tax strategy.`,
    eligibility: [
      'Businesses filing income-tax returns with recurring compliance obligations.',
      'Promoters or professionals facing notices, mismatch issues, or return corrections.',
      'Firms and companies needing advisory before assessment, response, or appeal.',
    ],
    documents: [
      'PAN, business constitution documents, and prior return acknowledgements.',
      'Books of account, ledgers, bank statements, and tax computation workings.',
      'Department notices, response history, and supporting invoices or contracts.',
    ],
    process: [
      'Review the filing or notice context and classify the issue.',
      'Prepare computation, reconciliations, and response strategy.',
      'Submit filings or responses and track further department action.',
      'Handle clarification, follow-up, and representation support.',
    ],
    timeline: 'Timelines vary by filing cycle and notice section, but notice-response work is typically front-loaded into the first 3-7 working days after document receipt.',
    penalties: [
      'Late filing fees and interest exposure.',
      'Escalated scrutiny because of mismatches or non-response.',
      'Unnecessary tax demand where reconciliations are weak or delayed.',
    ],
    scope: 'Return preparation, tax planning, notice response, scrutiny support, rectification, and representation assistance.',
    proof: `The firm has a long-standing tax and compliance practice in ${PRIMARY_CITY} and supports remote document-driven workflows for clients across ${SERVICE_AREA}.`,
    faq: [
      {
        question: 'Do you help only with ITR filing?',
        answer: 'No. The service also covers notice response, planning, reconciliations, representation support, and correction-driven follow-up.'
      },
      {
        question: 'Can this be handled remotely?',
        answer: 'Yes. Most income-tax advisory and notice-response work is document-led and can be handled securely without an in-person visit.'
      },
      {
        question: 'When should a business get help?',
        answer: 'Before filing, immediately after a notice arrives, or whenever mismatches, delayed compliance, or uncertainty around tax treatment appear.'
      },
    ],
    cta: `Share the filing year, entity type, and the specific tax issue. ${BRAND_NAME} will scope the next action and required documents.`,
  },
  {
    slug: 'gst-compliance',
    name: 'GST Compliance & Indirect Tax Support',
    searchIntent: 'commercial',
    audience: 'Businesses that need GST registration, return filing, reconciliations, or recurring compliance support.',
    intro: 'This service is built for businesses that need GST work done accurately and on schedule, with fewer reconciliation surprises and cleaner filing discipline.',
    eligibility: [
      'New businesses crossing registration thresholds or requiring voluntary GST registration.',
      'Operating businesses with monthly or quarterly return filing obligations.',
      'Businesses with ITC, classification, or mismatch issues that require review.',
    ],
    documents: [
      'PAN, Aadhaar, address proof, and constitution documents.',
      'Sales and purchase registers, invoice data, and GST portal credentials.',
      'Bank statements and supporting documents for reconciliations or registration.',
    ],
    process: [
      'Review business structure, turnover profile, and GST requirement.',
      'Prepare registration or return data with invoice-level checks.',
      'File returns and reconcile books, portal data, and credits.',
      'Address mismatch, classification, or process cleanup issues.',
    ],
    timeline: 'Registration timelines depend on document readiness. Return-filing work follows filing-cycle deadlines and should begin several days before due dates.',
    penalties: [
      'Late fees and interest for delayed returns.',
      'ITC leakage due to poor reconciliation or classification errors.',
      'Working-capital stress from incorrect output/input tax handling.',
    ],
    scope: 'GST registration, return filing, reconciliation, advisory, and corrective compliance support.',
    proof: 'The team supports recurring GST workflows for operating businesses and can run compliance through structured remote processes.',
    faq: [
      {
        question: 'Is this only for GST registration?',
        answer: 'No. It covers registration, regular returns, reconciliations, and problem-solving around GST process gaps.'
      },
      {
        question: 'Can you work with existing accountants?',
        answer: `Yes. ${BRAND_NAME} can either own the filing workflow or work as the review and escalation layer.`
      },
      {
        question: 'What is the biggest avoidable GST mistake?',
        answer: 'Treating return filing as a monthly clerical task instead of a reconciliation workflow. That is where many business losses begin.'
      },
    ],
    cta: 'Send the GSTIN, filing frequency, and the current pain point. The team will outline the immediate compliance and reconciliation steps.',
  },
  {
    slug: 'accounting-bookkeeping',
    name: 'Accounting & Bookkeeping',
    searchIntent: 'commercial',
    audience: 'Founders and business operators who need reliable books, reporting discipline, and cleaner finance operations.',
    intro: 'This service stabilizes the accounting layer so tax, audit, payroll, and management decisions are built on current and reviewable numbers.',
    eligibility: [
      'Businesses with delayed bookkeeping or fragmented finance records.',
      'Companies that need monthly books and management-ready reports.',
      'Businesses preparing for funding, audit, tax review, or process cleanup.',
    ],
    documents: [
      'Bank statements, invoices, expense records, payroll outputs, and prior ledgers.',
      'ERP or accounting-software exports, if available.',
      'Entity and tax registration details needed for setup and controls.',
    ],
    process: [
      'Assess the current bookkeeping backlog and system state.',
      'Normalize chart-of-accounts and posting conventions.',
      'Complete posting, reconciliation, and monthly close routines.',
      'Deliver reports that support compliance and decision-making.',
    ],
    timeline: 'Backlog clean-up is scoped first; recurring bookkeeping typically runs on monthly close cycles.',
    penalties: [
      'Tax and GST errors caused by weak books.',
      'Slow decisions because management reporting is stale or unreliable.',
      'Audit friction and avoidable rework during filings or diligence.',
    ],
    scope: 'Bookkeeping, monthly close support, reconciliations, reporting structure, and ledger cleanup.',
    proof: 'The service is positioned as a compliance-supporting finance layer, not a generic outsourcing page.',
    faq: [
      {
        question: 'Is this suitable for small businesses?',
        answer: 'Yes, especially where the owner is still compensating for inconsistent records or ad hoc bookkeeping.'
      },
      {
        question: 'Do you only clean backlog books?',
        answer: 'No. The stronger use case is combining cleanup with recurring monthly discipline so the problem does not recur.'
      },
      {
        question: 'How does this connect to tax compliance?',
        answer: 'Reliable books reduce GST mismatches, improve return accuracy, and shorten audit and filing cycles.'
      },
    ],
    cta: 'Share the entity type, bookkeeping frequency, and whether the issue is backlog, reporting, or process discipline.',
  },
  {
    slug: 'ngo-fcra-compliance',
    name: 'NGO, Trust & FCRA Compliance',
    searchIntent: 'commercial',
    audience: 'Trusts, NGOs, and charitable organizations handling registration, exemption, audit, CSR, or FCRA-linked compliance.',
    intro: `${BRAND_NAME} supports charitable and religious organisations that need registration, renewal, filing, and audit work handled with procedural accuracy.`,
    eligibility: [
      'Trusts and NGOs pursuing 12A, 80G, or registration changes.',
      'Organisations needing Form 10AB, annual filing, or audit support.',
      'Entities managing FCRA or CSR-linked compliance obligations.',
    ],
    documents: [
      'Trust deed or incorporation documents, PAN, and registration certificates.',
      'Financial statements, activity reports, donor records, and bank data.',
      'Prior exemption orders, FCRA records, or CSR registration details where applicable.',
    ],
    process: [
      'Assess entity status and current registration posture.',
      'Prepare application or renewal filings with supporting records.',
      'Review annual compliance, audit, and reporting requirements.',
      'Track follow-up and address procedural defects or gaps.',
    ],
    timeline: 'This work is deadline-sensitive around renewal windows and annual filing dates, so early document collation materially reduces risk.',
    penalties: [
      'Defective filings and delayed approvals.',
      'Loss of exemption continuity or procedural non-compliance.',
      'Operational disruption because records were not prepared in the required format.',
    ],
    scope: '12A/80G support, Form 10AB, trust audit, NGO registration support, CSR-linked compliance, and FCRA-oriented process assistance.',
    proof: 'This is one of the firm’s explicitly stated practice areas and has a distinct procedural content surface compared with general tax work.',
    faq: [
      {
        question: 'Do you help only with registration?',
        answer: 'No. The service covers ongoing compliance, audits, renewals, and procedural follow-up as well.'
      },
      {
        question: 'Is this content different from general tax pages?',
        answer: 'Yes. The entity type, approval workflow, and compliance records are materially different, which is why it deserves its own cluster.'
      },
      {
        question: `Can you support organisations outside ${PRIMARY_CITY}?`,
        answer: 'Yes. The service is document-heavy and can be delivered remotely for organisations in other locations.'
      },
    ],
    cta: 'Share the entity type, current registration status, and the filing or approval issue that needs to be resolved.',
  },
  {
    slug: 'nri-tax-advisory',
    name: 'NRI Tax & Cross-Border Compliance Advisory',
    searchIntent: 'commercial',
    audience: 'NRIs and returning residents who need India-linked tax compliance or planning support.',
    intro: 'This service handles India-side NRI tax and compliance questions where remittances, residency, filing, and cross-border tax treatment need precise interpretation.',
    eligibility: [
      'NRIs with India income, asset sales, or filing obligations.',
      'Returning residents with transition-year tax questions.',
      'Families coordinating India-side compliance with foreign tax positions.',
    ],
    documents: [
      'Passport and residency-period details.',
      'India income documents, sale documents, and bank statements.',
      'Prior returns and any foreign-tax records relevant to the issue.',
    ],
    process: [
      'Review residential status and India-linked income profile.',
      'Classify the filing or planning issue and required disclosures.',
      'Prepare tax position, filing support, or compliance response.',
      'Coordinate documentation for remote completion.',
    ],
    timeline: 'Most NRI advisory work starts with residential-status review and supporting document collation before filing or tax-planning decisions are taken.',
    penalties: [
      'Incorrect residential-status treatment.',
      'Misstated capital gains or remittance-related positions.',
      'Delayed or incomplete India-side filings.',
    ],
    scope: 'NRI return support, advisory on India-linked tax issues, planning, and remote compliance execution.',
    proof: 'The firm already positions itself as supporting NRIs and clients abroad, making this a valid national intent cluster.',
    faq: [
      {
        question: 'Can this be handled entirely online?',
        answer: 'Usually yes. NRI tax work is heavily document-based and well suited to remote execution.'
      },
      {
        question: 'Is this just for annual return filing?',
        answer: 'No. It also covers status review, planning, and issue-specific advisory.'
      },
      {
        question: 'Why is this separate from domestic tax pages?',
        answer: 'Because residential status, remittance, and cross-border treatment create a different decision surface from routine domestic filings.'
      },
    ],
    cta: 'Send the country of residence, India income type, and the specific filing or advisory issue for an initial scoping review.',
  },
  {
    slug: 'business-setup-tds-payroll',
    name: 'Business Setup, TDS & Payroll Compliance',
    searchIntent: 'commercial',
    audience: 'Founders and operating businesses that need registration and recurring employer-side compliance support.',
    intro: 'This cluster is designed for the high-intent business setup and recurring compliance work that changes by entity type, filing form, and operational stage.',
    eligibility: [
      'Promoters starting new business entities in India.',
      'Businesses needing TDS and payroll filing discipline.',
      'Companies that need registration-linked and recurring compliance support under one advisory relationship.',
    ],
    documents: [
      'Promoter KYC, address proof, and business activity details.',
      'Entity constitution details, partner/director data, and registration documents.',
      'Employee and deduction records for payroll or TDS workflows.',
    ],
    process: [
      'Confirm the business model and entity/compliance requirement.',
      'Prepare registration or recurring compliance workflow.',
      'File, reconcile, and monitor deadlines and supporting records.',
      'Maintain continuity through recurring monthly, quarterly, or annual cycles.',
    ],
    timeline: 'Registration and payroll/TDS timelines depend on entity type and document readiness, but the workflow is structured around statutory cycles rather than ad hoc tasks.',
    penalties: [
      'Delayed registrations and avoidable launch friction.',
      'TDS late filing fees and compliance leakage.',
      'Payroll tax errors that compound into employee and filing issues.',
    ],
    scope: 'Entity setup, MSME/Udyam, PAN/TAN, TDS returns, payroll compliance, and closely related operational filings.',
    proof: 'This is the strongest business-compliance acquisition cluster because the modifiers materially change the work and buyer intent.',
    faq: [
      {
        question: 'Why combine setup, TDS, and payroll in one hub?',
        answer: 'Because buyers often move from registration to recurring employer-side compliance within the same operating cycle.'
      },
      {
        question: 'Will each sub-service get its own page?',
        answer: 'Yes, but only where the variant changes the actual process, document set, or filing cadence.'
      },
      {
        question: 'Is this remote-friendly?',
        answer: 'Yes. Most of this work can be executed through structured document collection and deadline-managed filing workflows.'
      },
    ],
    cta: 'Share the entity stage, number of promoters or employees, and the specific registration or compliance problem to scope the next steps.',
  },
]);

const serviceVariants = replaceTenantTextDeep([
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'private-limited-company-registration',
    name: 'Private Limited Company Registration',
    searchIntent: 'commercial',
    audience: 'Promoters who need a private limited structure for scale, investment readiness, or governance requirements.',
    intro: 'This page targets buyers who have already narrowed the decision to a private limited company and need a registration workflow, not a generic startup article.',
    eligibility: [
      'Promoters choosing a private limited company for formal scale or investor readiness.',
      'Businesses that need a recognized company structure with director and shareholding records.',
      'Founders comparing private limited registration against LLP or proprietorship based on governance needs.',
    ],
    documents: [
      'PAN, Aadhaar, address proof, email, and mobile details of promoters/directors.',
      'Registered office proof and business activity description.',
      'Director and shareholding details required for incorporation filings.',
    ],
    process: [
      'Confirm suitability of private limited structure.',
      'Collect promoter, director, and office documents.',
      'Prepare incorporation filings and supporting declarations.',
      'Track incorporation approval and post-registration actions.',
    ],
    timeline: 'The timeline depends on document readiness and filing turnaround, but avoidable delay usually comes from incomplete promoter or office proofs.',
    penalties: [
      'Delayed launch because of defective incorporation filings.',
      'Wrong entity selection leading to governance or compliance friction later.',
      'Missed post-incorporation compliance because setup is treated as a one-step task.',
    ],
    scope: 'Private limited company registration support, filing preparation, and early compliance orientation.',
    proof: 'This page exists because entity choice meaningfully changes compliance and buyer intent.',
    faq: [
      { question: 'Why is this separate from LLP registration?', answer: 'Because the governance structure, compliance load, and buyer decision are materially different.' },
      { question: 'Is this page meant for generic startup advice?', answer: 'No. It is a transaction-focused page for buyers already evaluating private limited incorporation.' },
      { question: `Can ${BRAND_NAME} help after registration?`, answer: 'Yes. The surrounding business-setup cluster is designed to continue into recurring compliance.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'llp-registration',
    name: 'LLP Registration',
    searchIntent: 'commercial',
    audience: 'Promoters who want a formal partnership structure with LLP compliance obligations.',
    intro: 'This page targets LLP registration intent specifically, rather than mixing it into a generic company-registration page.',
    eligibility: [
      'Partners evaluating LLP over company or partnership formats.',
      'Professional or services-led businesses preferring LLP structure.',
      'Promoters who need limited liability with partnership-style participation.',
    ],
    documents: [
      'Partner KYC and address documents.',
      'Registered office proof and activity details.',
      'Partner contribution and LLP agreement inputs.',
    ],
    process: [
      'Validate LLP suitability and promoter structure.',
      'Prepare partner, office, and agreement inputs.',
      'Complete registration filings and approval tracking.',
      'Map the early compliance requirements after setup.',
    ],
    timeline: 'Document quality and LLP agreement readiness usually determine speed more than portal activity alone.',
    penalties: [
      'Entity mismatch if promoters choose LLP without understanding compliance tradeoffs.',
      'Registration rework from weak agreement or partner details.',
      'Post-registration compliance gaps if incorporation is handled in isolation.',
    ],
    scope: 'LLP registration support and handoff into ongoing compliance.',
    proof: 'LLP searches reflect distinct buyer intent and deserve a dedicated commercial page.',
    faq: [
      { question: 'Should LLP and private limited live on one page?', answer: 'No. The user is already making a structure choice, so separate commercial pages reduce cannibalization and improve intent match.' },
      { question: 'Can this be handled remotely?', answer: 'Yes, provided promoter and office documents are complete.' },
      { question: 'Does this include ongoing compliance?', answer: 'Registration is the starting point, but the cluster links into recurring compliance support.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'partnership-firm-registration',
    name: 'Partnership Firm Registration',
    searchIntent: 'commercial',
    audience: 'Partners looking for a traditional partnership structure and related registration support.',
    intro: 'This page serves partnership-firm registration intent where the business is not choosing LLP or company structure.',
    eligibility: [
      'Promoters intentionally selecting a partnership format.',
      'Businesses where partner arrangements and deed drafting are central.',
      'Buyers who need registration-linked tax and setup guidance.',
    ],
    documents: [
      'Partner KYC, address proof, and business details.',
      'Firm name and principal place of business details.',
      'Partnership deed inputs and supporting records.',
    ],
    process: [
      'Confirm that partnership is the right structure.',
      'Prepare deed and partner documentation.',
      'Complete registration steps and registration-linked tax setup.',
      'Plan recurring tax and operational compliance.',
    ],
    timeline: 'Deed finalization and partner document completeness are the usual pace-setting steps.',
    penalties: [
      'Registration delays from poor deed preparation.',
      'Tax and compliance issues where setup is not mapped to recurring obligations.',
      'Entity mismatch where LLP or company would have been more suitable.',
    ],
    scope: 'Partnership registration and linked compliance orientation.',
    proof: 'The legal structure and documents differ enough to justify a separate page.',
    faq: [
      { question: 'Why not merge this with LLP registration?', answer: 'Because users searching for partnership registration are not asking the same question as LLP buyers.' },
      { question: 'Does this page cover tax setup too?', answer: 'Yes, the workflow includes registration-linked compliance orientation.' },
      { question: `Can ${BRAND_NAME} advise on structure choice?`, answer: 'Yes. If partnership is not the best fit, that should be identified before filing begins.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'proprietorship-registration',
    name: 'Proprietorship Registration',
    searchIntent: 'commercial',
    audience: 'Solo founders and small businesses needing a proprietorship setup path.',
    intro: 'This page is built for founders looking for the simplest operating structure and the registrations that usually surround it.',
    eligibility: [
      'Single-owner businesses launching quickly.',
      'Founders who do not require company or partnership structure immediately.',
      'Businesses that need tax, GST, or bank-linked setup support around proprietorship operation.',
    ],
    documents: [
      'Owner KYC, address proof, and business activity details.',
      'Business address and bank-related support documents.',
      'GST or registration-linked supporting records where needed.',
    ],
    process: [
      'Confirm proprietorship suitability against business goals.',
      'Prepare owner and business records needed for setup.',
      'Complete the registrations that create an operable proprietorship profile.',
      'Map next-step GST or tax obligations if triggered.',
    ],
    timeline: 'This is often the fastest setup route, but it still depends on the surrounding registrations needed to operate cleanly.',
    penalties: [
      'Informal launch without the registrations needed for practical operations.',
      'Later rework if the chosen structure no longer fits scale or ownership needs.',
      'Tax friction when proprietorship setup is treated as non-compliance work.',
    ],
    scope: 'Proprietorship setup guidance and linked registration support.',
    proof: 'This page is distinct because the buyer is usually optimizing for simplicity and speed, not corporate structure.',
    faq: [
      { question: 'Is proprietorship the same as company registration?', answer: 'No. The structure, ownership model, and compliance load are different.' },
      { question: 'Why is this page needed separately?', answer: 'Because the commercial intent and setup path differ from LLP and private limited searches.' },
      { question: 'Can this evolve into later compliance support?', answer: 'Yes. The parent cluster is meant to carry that transition.' },
    ],
  },
  {
    serviceSlug: 'gst-compliance',
    slug: 'gst-registration',
    name: 'GST Registration',
    searchIntent: 'commercial',
    intro: 'This page captures GST registration intent specifically, where the buyer is preparing to start or regularize GST compliance.',
    audience: 'Businesses crossing thresholds, selling interstate, or otherwise requiring GST registration.',
    eligibility: [
      'Businesses meeting GST registration triggers or registering voluntarily.',
      'Founders needing GST before invoicing, vendor onboarding, or expansion.',
      'Businesses that need registration-linked setup and supporting documentation.',
    ],
    documents: [
      'PAN, Aadhaar, address proof, and business constitution documents.',
      'Principal place of business proof and bank details.',
      'Promoter or authorised signatory records.',
    ],
    process: [
      'Assess whether registration is required or strategically useful.',
      'Prepare business and promoter documents.',
      'Submit registration filings and respond to clarifications if raised.',
      'Hand off into return-filing discipline after approval.',
    ],
    timeline: 'Speed is mainly driven by how cleanly business, address, and authorised-signatory documents are prepared.',
    penalties: [
      'Delayed invoicing or operations because GST is not in place.',
      'Poor registration setup leading to later filing and compliance stress.',
      'Tax exposure where businesses wait too long to regularize registration.',
    ],
    scope: 'GST registration support and immediate post-registration compliance orientation.',
    proof: 'Registration intent is a distinct buying stage and should not be buried in a broad GST hub page.',
    faq: [
      { question: 'Should GST registration and return filing share one page?', answer: 'No. The user intent and the work stage are different.' },
      { question: 'Can you help after registration?', answer: 'Yes. The cluster links directly into GST return-filing support.' },
      { question: 'What usually causes delays?', answer: 'Document inconsistencies and weak business-address support are the common causes.' },
    ],
  },
  {
    serviceSlug: 'gst-compliance',
    slug: 'gst-return-filing',
    name: 'GST Return Filing',
    searchIntent: 'commercial',
    intro: 'This page targets recurring GST return-filing intent, where the buyer wants an ongoing filing and reconciliation workflow.',
    audience: 'Registered businesses that need recurring GST returns filed accurately and consistently.',
    eligibility: [
      'Registered businesses with monthly or quarterly GST filing obligations.',
      'Businesses with reconciliation or ITC pain points.',
      'Operators who need a filing partner rather than one-time registration help.',
    ],
    documents: [
      'GSTIN and filing credentials.',
      'Sales and purchase data, invoice records, and bank data.',
      'Prior filing history and mismatch context where relevant.',
    ],
    process: [
      'Review filing cycle and data sources.',
      'Reconcile books, invoices, and portal data.',
      'Prepare and file returns on the correct cycle.',
      'Track mismatch and exception issues before they compound.',
    ],
    timeline: 'This is a recurring deadline-driven workflow, so preparation must begin before statutory due dates rather than on the due date itself.',
    penalties: [
      'Late fees and interest.',
      'Input credit leakage and mismatch escalation.',
      'Ongoing compliance stress because filing is not tied to reconciliations.',
    ],
    scope: 'Recurring GST returns, reconciliations, and related filing support.',
    proof: 'This page exists separately because recurring filing buyers behave differently from registration-stage buyers.',
    faq: [
      { question: 'Is this only data entry and portal filing?', answer: 'No. The value is in reconciliation discipline and early exception handling.' },
      { question: 'Can it work with in-house accounting?', answer: 'Yes. The filing workflow can sit on top of existing accounting operations.' },
      { question: 'Why not keep this under a generic GST service page only?', answer: 'Because the buyer intent is narrower, more commercial, and more recurring.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'tds-return-filing-form-24q',
    name: 'TDS Return Filing - Form 24Q',
    searchIntent: 'commercial',
    intro: 'This page is for salary-related TDS return filing intent tied specifically to Form 24Q.',
    audience: 'Employers and payroll operators handling salary TDS compliance.',
    eligibility: [
      'Entities deducting tax from salaries.',
      'Employers preparing quarterly salary TDS returns.',
      'Businesses with payroll and TDS workflow cleanup needs.',
    ],
    documents: [
      'Payroll records and employee deduction data.',
      'TAN and prior return data.',
      'Quarter-wise payment and challan details.',
    ],
    process: [
      'Review payroll and deduction records.',
      'Prepare Form 24Q data and reconcile challans.',
      'File the return and correct mismatches if needed.',
      'Carry the workflow into the next quarter cleanly.',
    ],
    timeline: 'This is a quarter-bound filing workflow and should run before the return deadline, not after payroll closes without review.',
    penalties: [
      'Late fees and interest.',
      'Employee deduction mismatches and return defects.',
      'Quarterly rework because challan and payroll records are not aligned.',
    ],
    scope: 'Form 24Q preparation, review, filing, and correction support.',
    proof: 'Form-level intent changes the user problem enough to merit a separate page.',
    faq: [
      { question: 'Why split 24Q and 26Q?', answer: 'Because salary TDS and non-salary TDS are different workflows with different buyer language.' },
      { question: 'Can this integrate with payroll support?', answer: 'Yes. This page intentionally sits inside the payroll/TDS cluster.' },
      { question: 'Who should use this page?', answer: 'Employers and payroll operators with salary TDS obligations.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'tds-return-filing-form-26q',
    name: 'TDS Return Filing - Form 26Q',
    searchIntent: 'commercial',
    intro: 'This page targets non-salary TDS return-filing intent tied to Form 26Q.',
    audience: 'Businesses deducting TDS on vendor, contractor, or other non-salary payments.',
    eligibility: [
      'Businesses with non-salary TDS deductions.',
      'Accounts teams preparing quarterly TDS compliance.',
      'Businesses with challan, vendor, or return-error cleanup needs.',
    ],
    documents: [
      'Vendor payment registers and deduction records.',
      'TAN, challan data, and prior filing records.',
      'Quarter-wise supporting entries and deduction logic.',
    ],
    process: [
      'Review payment and deduction data.',
      'Prepare Form 26Q data with challan reconciliation.',
      'File the return and resolve any defects or mismatches.',
      'Improve the quarter-close workflow for repeat compliance.',
    ],
    timeline: 'Quarterly TDS work should be prepared from source ledgers and challan data well before the due date.',
    penalties: [
      'Late fees and interest.',
      'Vendor record mismatches and filing corrections.',
      'Repeat compliance failure where deduction and filing workflows are disconnected.',
    ],
    scope: 'Form 26Q review, preparation, filing, and correction support.',
    proof: '26Q intent is distinct enough from 24Q to support a separate page.',
    faq: [
      { question: 'Can 26Q live on the same page as 24Q?', answer: 'Not in v1. The buyer language and practical workflow differ enough to avoid a merged page.' },
      { question: 'Is this recurring work?', answer: 'Yes. It is a recurring quarterly workflow, not a one-time filing event.' },
      { question: 'Does this include correction support?', answer: 'Yes, where defects or mismatch issues appear.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'payroll-compliance',
    name: 'Payroll Compliance',
    searchIntent: 'commercial',
    intro: 'This page targets recurring payroll-compliance intent, where filings, deductions, and employee-side tax processing need consistency.',
    audience: 'Employers and growing businesses running payroll and tax-linked employee compliance.',
    eligibility: [
      'Businesses moving from ad hoc salary handling to structured payroll.',
      'Employers that need monthly payroll and linked tax compliance support.',
      'Businesses where payroll output affects TDS and financial reporting accuracy.',
    ],
    documents: [
      'Employee master data and salary structure details.',
      'Monthly payroll records and deduction components.',
      'Prior payroll outputs and compliance history where cleanup is needed.',
    ],
    process: [
      'Assess salary structure and deduction workflow.',
      'Establish recurring payroll processing cadence.',
      'Link payroll outputs to TDS and reporting requirements.',
      'Monitor compliance exceptions and correct them early.',
    ],
    timeline: 'Payroll compliance is monthly by nature and degrades quickly when handled as an occasional clerical task.',
    penalties: [
      'Inaccurate deductions and employee-side tax issues.',
      'Quarter-end TDS stress because payroll records are inconsistent.',
      'Operational drag from manual or unreviewed payroll handling.',
    ],
    scope: 'Payroll process support with deduction and compliance alignment.',
    proof: 'This page is distinct from TDS form pages because the buyer problem begins earlier in the monthly operating workflow.',
    faq: [
      { question: 'Why separate payroll compliance from TDS return filing?', answer: 'Because payroll compliance starts with salary processing, while TDS pages target filing-stage intent.' },
      { question: 'Who should land here?', answer: 'Employers with recurring payroll discipline problems, not one-off setup buyers.' },
      { question: 'Can this connect with accounting support?', answer: 'Yes. Payroll errors often flow directly into accounting and TDS issues.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'msme-udyam-registration',
    name: 'MSME / Udyam Registration',
    searchIntent: 'commercial',
    intro: 'This page is for businesses that need MSME / Udyam registration as a discrete setup task, not as a buried bullet in a general registration hub.',
    audience: 'Small and medium businesses seeking formal registration and related operating readiness.',
    eligibility: [
      'New or existing businesses that qualify for MSME / Udyam registration.',
      'Businesses asked to provide Udyam details for vendor or financing workflows.',
      'Founders handling early-stage registration cleanup.',
    ],
    documents: [
      'Business identity and promoter details.',
      'Activity and registration-linked supporting records.',
      'Existing tax or business setup records where applicable.',
    ],
    process: [
      'Confirm business profile and registration need.',
      'Prepare the data points and supporting records required.',
      'Complete the registration workflow.',
      'Position the business for follow-on compliance tasks where needed.',
    ],
    timeline: 'The work is usually quick once promoter and business details are consistent and ready for filing.',
    penalties: [
      'Operational delay where Udyam details are required for downstream workflows.',
      'Registration errors caused by rushed or inconsistent data.',
      'Missed follow-on compliance because setup tasks are fragmented.',
    ],
    scope: 'MSME / Udyam registration support within the broader setup cluster.',
    proof: 'The modifier maps to a real registration action and a real commercial search.',
    faq: [
      { question: 'Why is this not just part of a generic startup page?', answer: 'Because MSME / Udyam registration is a distinct search and action intent.' },
      { question: 'Can this be done remotely?', answer: 'Yes, with complete business details and supporting records.' },
      { question: 'Does this connect to later compliance?', answer: 'Yes. It sits inside the broader business-setup cluster intentionally.' },
    ],
  },
  {
    serviceSlug: 'business-setup-tds-payroll',
    slug: 'pan-tan-application',
    name: 'PAN / TAN Application',
    searchIntent: 'commercial',
    intro: 'This page targets PAN/TAN application intent that often appears as a practical blocker inside business setup and TDS workflows.',
    audience: 'New entities and businesses that need PAN/TAN setup to move into banking, payroll, or TDS compliance.',
    eligibility: [
      'New entities needing PAN or TAN before operations normalize.',
      'Businesses preparing for TDS and payroll compliance.',
      'Promoters cleaning up registration-linked identity gaps.',
    ],
    documents: [
      'Entity or promoter KYC records.',
      'Constitution and address documents.',
      'Supporting registration details tied to the entity setup.',
    ],
    process: [
      'Identify whether PAN, TAN, or both are required.',
      'Prepare entity and address support documents.',
      'Complete the application workflow and track issuance.',
      'Link the outcome into the next compliance step.',
    ],
    timeline: 'The process is straightforward when entity details are already stabilized; delay usually comes from upstream setup gaps.',
    penalties: [
      'Delays in payroll, TDS, and banking workflows.',
      'Rework if entity details are inconsistent across setup steps.',
      'Operational stoppage where PAN/TAN is a prerequisite to other actions.',
    ],
    scope: 'PAN/TAN application support inside the setup cluster.',
    proof: 'This is a high-intent setup modifier with real downstream operational consequences.',
    faq: [
      { question: 'Why give PAN/TAN its own page?', answer: 'Because buyers often search for this exact blocker rather than broad registration help.' },
      { question: 'Does it connect to TDS filing?', answer: 'Yes. TAN especially sits directly upstream of TDS workflows.' },
      { question: 'Can this be bundled with entity setup?', answer: 'Yes, but the page still serves a distinct search intent.' },
    ],
  },
  {
    serviceSlug: 'income-tax-advisory',
    slug: 'income-tax-notice-response',
    name: 'Income Tax Notice Response',
    searchIntent: 'commercial',
    intro: 'This page serves urgent notice-response intent where the user needs action, not a generic tax-advice article.',
    audience: 'Businesses and individuals who have already received an income-tax notice and need an immediate response path.',
    eligibility: [
      'Taxpayers who have received an income-tax notice.',
      'Businesses or individuals facing time-bound department response windows.',
      'Cases where filing mismatch, clarification, or scrutiny support is required.',
    ],
    documents: [
      'The notice itself and all annexures.',
      'Relevant return acknowledgements and tax workings.',
      'Supporting invoices, bank records, ledgers, or explanation documents.',
    ],
    process: [
      'Classify the notice and the statutory response requirement.',
      'Collect records and build a defensible explanation or filing response.',
      'Submit and track the response within the notice window.',
      'Handle follow-up, rectification, or escalation if needed.',
    ],
    timeline: 'Notice-response work should begin immediately after receipt. Delay narrows available options and increases avoidable stress.',
    penalties: [
      'Missed response windows.',
      'Weak or incomplete submissions that worsen department action.',
      'Unnecessary tax demands where support records are not organized early.',
    ],
    scope: 'Notice classification, response preparation, filing, and follow-up support.',
    proof: 'This intent is urgent and materially different from general advisory, so it deserves a separate conversion-oriented page.',
    faq: [
      { question: 'Why not leave this only as a blog topic?', answer: 'Because users with a live notice need a commercial response page, not only informational content.' },
      { question: 'How quickly should someone act?', answer: 'Immediately. The first review should happen as soon as the notice is available.' },
      { question: 'Can this be handled remotely?', answer: 'Yes. Most notice-response work is document-driven and can be handled quickly through remote coordination.' },
    ],
  },
]);

const localServices = [
  {
    locationSlug: PRIMARY_LOCATION_SLUG,
    serviceSlug: 'chartered-accountant',
    name: `Chartered Accountant in ${PRIMARY_CITY}`,
    searchIntent: 'local-commercial',
    audience: `Business owners and individuals specifically looking for a CA in ${PRIMARY_CITY}.`,
    intro: `This page exists because local “CA in ${PRIMARY_CITY}” intent is a genuine service-discovery query, not a city-token rewrite of a national compliance page.`,
    eligibility: [
      `Businesses and individuals looking for a ${PRIMARY_CITY}-based CA relationship.`,
      'Clients who prefer a local office with remote support options.',
      'Buyers comparing local trust, accessibility, and practice depth.',
    ],
    documents: [
      'Basic entity or personal tax context for the first scoping discussion.',
      'Recent filing history or notice copy if the issue is live.',
      'Any registration or accounting records relevant to the consultation.',
    ],
    process: [
      'Share the service need and current issue.',
      'Receive the required document list and scoping response.',
      'Schedule consultation or remote document review.',
      'Move into the service workflow with a local point of contact.',
    ],
    timeline: 'Initial scoping can begin quickly once the service need and basic records are shared.',
    penalties: [
      'Choosing a provider based only on generic search pages without service-fit clarity.',
      'Delay in local consultation where the issue is already time-sensitive.',
      'Mis-scoping the problem before the right compliance workflow begins.',
    ],
    scope: 'Local CA access backed by the broader tax, GST, audit, and compliance practice.',
    proof: `Office in ${PRIMARY_CITY} with an established practice and remote-friendly workflow for nearby and outstation clients.`,
    faq: [
      { question: 'Is this only for in-person clients?', answer: `No. The office is in ${PRIMARY_CITY}, but many workflows can still be handled remotely.` },
      { question: 'Why keep this local page?', answer: 'Because local CA discovery intent is real and materially different from national service pages.' },
      { question: 'What should a client share first?', answer: 'The specific service requirement, entity type, and whether there is a deadline or notice involved.' },
    ],
  },
  {
    locationSlug: PRIMARY_LOCATION_SLUG,
    serviceSlug: 'auditor',
    name: `Auditor in ${PRIMARY_CITY}`,
    searchIntent: 'local-commercial',
    audience: `Businesses looking for an auditor in ${PRIMARY_CITY} with tax and compliance depth.`,
    intro: `This page targets buyers who search for a ${PRIMARY_CITY} auditor and want local accessibility plus broader compliance capability.`,
    eligibility: [
      'Businesses preparing for audit or review-linked compliance work.',
      `Operators looking for an auditor in ${PRIMARY_CITY} rather than a generic online service.`,
      'Clients that need local credibility and ongoing financial discipline support.',
    ],
    documents: [
      'Entity profile and prior audit or accounting context.',
      'Books, financial statements, and timeline-related information.',
      'Any compliance or reporting issues tied to the audit requirement.',
    ],
    process: [
      'Clarify the type of audit or review requirement.',
      'Review books, records, and timeline needs.',
      'Map audit preparation and related compliance dependencies.',
      'Proceed with the required audit-support workflow.',
    ],
    timeline: 'Audit work is smoother when records are reviewed before deadline pressure builds; local accessibility helps speed the first review.',
    penalties: [
      'Compressed audit timelines caused by late preparation.',
      'Weak books leading to avoidable rework and findings.',
      'Choosing a page with local keywords but no real office proof.',
    ],
    scope: 'Audit-focused local discovery page tied to the firm’s broader accounting and compliance capability.',
    proof: `${OFFICE_LABEL}, longstanding practice, and direct local consultation channel in ${PRIMARY_CITY}.`,
    faq: [
      { question: `Why is this page separate from CA in ${PRIMARY_CITY}?`, answer: 'Because auditor intent is narrower and more business-focused than generic CA discovery.' },
      { question: 'Can audit prep begin remotely?', answer: 'Yes, but local consultation remains available where needed.' },
      { question: 'Who should land here?', answer: 'Businesses that already know they need audit-oriented support.' },
    ],
  },
  {
    locationSlug: PRIMARY_LOCATION_SLUG,
    serviceSlug: 'gst-consultant',
    name: `GST Consultant in ${PRIMARY_CITY}`,
    searchIntent: 'local-commercial',
    audience: `Businesses specifically searching for local GST support in ${PRIMARY_CITY}.`,
    intro: 'This page is justified because local GST consultant intent reflects service discovery with local trust preference, not just a city swap.',
    eligibility: [
      `${PRIMARY_CITY} businesses needing GST registration or returns.`,
      'Nearby businesses that want a local advisor with remote support capacity.',
      'Businesses facing GST mismatch or filing process issues.',
    ],
    documents: [
      'GSTIN or registration-stage business details.',
      'Invoice, purchase, and filing history if already registered.',
      'Any mismatch notices or pending return context.',
    ],
    process: [
      'Review the GST stage: registration, filing, or issue resolution.',
      'Collect records and scope the workflow.',
      'Start filing or corrective action with a local advisor available.',
      'Maintain recurring compliance if needed.',
    ],
    timeline: 'Initial local scoping can begin quickly once GST stage and records are clear.',
    penalties: [
      'Late fees and GST errors where support is delayed.',
      'Weak reconciliation causing repeat filing issues.',
      'Landing on local pages that have no genuine local proof or support model.',
    ],
    scope: 'Local GST consultant page connected to the broader GST compliance service line.',
    proof: `${PRIMARY_CITY} office, local discovery intent match, and the ability to run ongoing GST workflows.`,
    faq: [
      { question: 'Is this page only for local clients?', answer: 'It is built for local-intent discovery, but nearby and remote workflows can still be supported.' },
      { question: 'Why not generate this page for every city?', answer: 'Because city swapping without local proof would create thin, redundant pages.' },
      { question: 'What issues fit this page best?', answer: 'GST registration, recurring return filing, and mismatch-led support for local businesses.' },
    ],
  },
  {
    locationSlug: PRIMARY_LOCATION_SLUG,
    serviceSlug: 'company-registration-consultant',
    name: `Company Registration Consultant in ${PRIMARY_CITY}`,
    searchIntent: 'local-commercial',
    audience: `Promoters in or around ${PRIMARY_CITY} who want local guidance on business registration choices.`,
    intro: 'This page targets local company-registration consultant intent, where buyers want local consultation before choosing the business structure.',
    eligibility: [
      `${PRIMARY_CITY} founders evaluating company or LLP setup.`,
      'Promoters that want local consultation before filing national registration workflows.',
      'Businesses that need setup plus tax/GST follow-through from the same advisor.',
    ],
    documents: [
      'Promoter KYC and basic business activity details.',
      'Preferred structure or shortlisted options, if any.',
      'Office proof and early registration records where available.',
    ],
    process: [
      'Clarify whether the need is company, LLP, partnership, or proprietorship registration.',
      'Review promoter and office records.',
      'Choose the right variant workflow.',
      'Move into the national registration process with local support.',
    ],
    timeline: 'Local consultation usually accelerates structure selection, which is often the main delay before registration begins.',
    penalties: [
      'Choosing the wrong structure because the decision is rushed.',
      'Registration delay from incomplete promoter or office documents.',
      'Fragmented setup where registration and follow-on compliance are handled separately.',
    ],
    scope: 'Local entry page for the business-setup cluster, not a duplicate of national variant pages.',
    proof: `${PRIMARY_CITY} office, local consultation access, and direct handoff into the structured setup variants.`,
    faq: [
      { question: 'Why keep both this page and the national registration pages?', answer: 'Because this page serves local consultant-discovery intent, while the national pages serve variant-specific transaction intent.' },
      { question: `Can a ${PRIMARY_CITY} founder still choose a remote workflow?`, answer: 'Yes. Local discovery does not force an in-person-heavy process.' },
      { question: 'Does this page replace the variant pages?', answer: 'No. It routes the user into the correct registration path.' },
    ],
  },
];

const locationDefinitions = {
  [PRIMARY_LOCATION_SLUG]: {
    slug: PRIMARY_LOCATION_SLUG,
    name: PRIMARY_CITY,
    region: REGION_NAME,
    country: COUNTRY_NAME,
    officeLabel: OFFICE_LABEL,
    serviceModel: `Local meetings are available in ${PRIMARY_CITY}, with remote document handling for nearby and outstation clients.`,
    trustSignals: [
      `Established office in ${PRIMARY_CITY}.`,
      'Longstanding tax, audit, and compliance practice.',
      'Remote-friendly processes for clients outside the immediate office radius.',
    ],
  },
};

const parentLinks = {
  'income-tax-advisory': ['/services/income-tax-advisory/income-tax-notice-response', '/blog/received-an-income-tax-notice-what-you-should-do-immediately'],
  'gst-compliance': ['/services/gst-compliance/gst-registration', '/services/gst-compliance/gst-return-filing'],
  'accounting-bookkeeping': [
    '/blog/month-end-bookkeeping-checklist-for-growing-businesses',
    '/blog/statutory-audit-preparation-checklist-for-sme-finance-teams',
  ],
  'ngo-fcra-compliance': ['/privacy'],
  'nri-tax-advisory': ['/blog'],
  'business-setup-tds-payroll': ['/services/business-setup-tds-payroll/private-limited-company-registration', '/services/business-setup-tds-payroll/llp-registration'],
};

function buildRelatedPaths(basePaths, nicheSlug, fallbackPath) {
  const taxonomyEntry = getTaxonomyEntry(nicheSlug);
  const pillarPaths = taxonomyEntry && Array.isArray(taxonomyEntry.pillar_pages)
    ? taxonomyEntry.pillar_pages
    : [];

  return Array.from(new Set([
    ...(Array.isArray(basePaths) ? basePaths : []),
    ...pillarPaths,
    fallbackPath,
    '/editorial-policy',
  ].filter(Boolean))).slice(0, 5);
}

function mapLocalIntentToNiche(serviceSlug) {
  const slug = String(serviceSlug || '');
  if (slug === 'gst-consultant') {
    return 'gst-compliance';
  }
  if (slug === 'company-registration-consultant') {
    return 'business-setup-tds-payroll';
  }
  if (slug === 'auditor') {
    return 'accounting-bookkeeping';
  }
  return 'income-tax-advisory';
}

function slugify(value) {
  return String(value || '')
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
}

function tokenize(value) {
  return new Set(
    normalizeWhitespace(stripHtml(String(value || '')))
      .toLowerCase()
      .split(/[^a-z0-9]+/)
      .filter((token) => token && token.length > 2)
  );
}

function getJaccardSimilarity(left, right) {
  const intersection = new Set([...left].filter((token) => right.has(token)));
  const union = new Set([...left, ...right]);
  if (union.size === 0) {
    return 0;
  }

  return intersection.size / union.size;
}

function buildMetaTitle(page) {
  return buildBrandedTitle(page.metaTitleBase || page.name);
}

function buildPageDescription(page) {
  if (normalizeWhitespace(page.metaDescriptionOverride || '').length > 0) {
    return buildMetaDescription(page.metaDescriptionOverride, {
      maxLength: 160,
      fallback: `${page.name} support from ${BRAND_NAME}.`,
    });
  }

  const source = [
    page.intro,
    page.timeline,
    `Scope: ${page.scope}`,
  ].filter(Boolean).join(' ');

  return buildMetaDescription(source, {
    maxLength: 160,
    fallback: `${page.name} support from ${BRAND_NAME}.`,
  });
}

function getPageTokens(page) {
  const text = [
    page.name,
    page.intro,
    page.audience,
    page.eligibility.join(' '),
    page.documents.join(' '),
    page.process.join(' '),
    page.timeline,
    page.penalties.join(' '),
    page.scope,
    page.proof,
    page.faq.map((item) => `${item.question} ${item.answer}`).join(' '),
  ].join(' ');

  return tokenize(text);
}

function assignUniqueness(pages) {
  return pages.map((page) => {
    const siblings = pages.filter((candidate) => candidate !== page && candidate.pageFamily === page.pageFamily);
    const pageTokens = getPageTokens(page);
    const maxSimilarity = siblings.reduce((currentMax, sibling) => {
      return Math.max(currentMax, getJaccardSimilarity(pageTokens, getPageTokens(sibling)));
    }, 0);
    const uniquenessScore = Number((1 - maxSimilarity).toFixed(3));

    return {
      ...page,
      uniquenessScore,
    };
  });
}

function buildEligibility(page) {
  const contentModules = [
    page.intro,
    page.audience,
    page.eligibility.join(' '),
    page.documents.join(' '),
    page.process.join(' '),
    page.timeline,
    page.penalties.join(' '),
    page.scope,
    page.proof,
    page.faq.length ? page.faq.map((item) => item.question + item.answer).join(' ') : '',
    page.cta,
  ].filter((value) => normalizeWhitespace(value).length > 0);
  const moduleCount = contentModules.length;
  const hasCommercialIntent = /commercial/.test(page.searchIntent);
  const eligibilityIssues = [];

  if (!hasCommercialIntent) {
    eligibilityIssues.push('search intent is not commercial enough');
  }

  if (moduleCount < 6) {
    eligibilityIssues.push('insufficient unique content modules');
  }

  if ((page.uniquenessScore || 0) < 0.4) {
    eligibilityIssues.push('uniqueness score below 0.4');
  }

  return {
    ...page,
    moduleCount,
    publishStatus: page.publishStatus || (eligibilityIssues.length === 0 ? 'indexed' : 'noindex'),
    eligibilityIssues,
  };
}

function createHubPage(definition) {
  return {
    ...definition,
    slug: definition.slug,
    nicheSlug: definition.slug,
    pageFamily: 'service_hub',
    canonicalPath: `/services/${definition.slug}`,
    parentPath: '/services',
    metaTitleBase: `${definition.name} in India`,
    relatedPaths: buildRelatedPaths(parentLinks[definition.slug], definition.slug, '/blog'),
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Services', path: '/services' },
      { name: definition.name, path: `/services/${definition.slug}` },
    ],
  };
}

function createVariantPage(definition) {
  const parent = serviceHubs.find((service) => service.slug === definition.serviceSlug);
  return {
    ...definition,
    nicheSlug: definition.serviceSlug,
    pageFamily: 'service_variant',
    canonicalPath: `/services/${definition.serviceSlug}/${definition.slug}`,
    parentPath: `/services/${definition.serviceSlug}`,
    metaTitleBase: `${definition.name} in India`,
    parentName: parent ? parent.name : humanizeSlug(definition.serviceSlug),
    relatedPaths: buildRelatedPaths([
      `/services/${definition.serviceSlug}`,
      ...serviceVariants
        .filter((candidate) => candidate.serviceSlug === definition.serviceSlug && candidate.slug !== definition.slug)
        .slice(0, 2)
        .map((candidate) => `/services/${candidate.serviceSlug}/${candidate.slug}`),
    ], definition.serviceSlug, '/blog'),
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Services', path: '/services' },
      { name: parent ? parent.name : humanizeSlug(definition.serviceSlug), path: `/services/${definition.serviceSlug}` },
      { name: definition.name, path: `/services/${definition.serviceSlug}/${definition.slug}` },
    ],
  };
}

function createLocalPage(definition) {
  const location = locationDefinitions[definition.locationSlug];
  const nicheSlug = definition.nicheSlug || mapLocalIntentToNiche(definition.serviceSlug);
  return {
    ...definition,
    nicheSlug,
    pageFamily: 'local_service',
    canonicalPath: `/locations/${definition.locationSlug}/${definition.serviceSlug}`,
    parentPath: `/locations/${definition.locationSlug}`,
    metaTitleBase: definition.name,
    location,
    relatedPaths: buildRelatedPaths([
      `/services/${nicheSlug}`,
      '/services/business-setup-tds-payroll',
      '/services/gst-compliance',
      '/services/income-tax-advisory',
    ], nicheSlug, '/blog'),
    breadcrumbs: [
      { name: 'Home', path: '/' },
      { name: 'Locations', path: '/locations' },
      { name: location ? location.name : humanizeSlug(definition.locationSlug), path: `/locations/${definition.locationSlug}` },
      { name: definition.name, path: `/locations/${definition.locationSlug}/${definition.serviceSlug}` },
    ],
    localProof: {
      officeAddress: OFFICE_ADDRESS,
      officeLabel: location ? location.officeLabel : 'Local office',
      serviceModel: location ? location.serviceModel : '',
      trustSignals: location ? location.trustSignals : [],
    },
  };
}

function buildPageInventory() {
  const pages = applyGrowthOverrides([
    ...serviceHubs.map(createHubPage),
    ...serviceVariants.map(createVariantPage),
    ...localServices.map(createLocalPage),
  ]);

  return enrichProgrammaticPages(assignUniqueness(pages).map(buildEligibility));
}

function getIndexablePages() {
  return buildPageInventory().filter((page) => page.publishStatus === 'indexed');
}

function getPageFamilies() {
  return {
    service_hub: 'services',
    service_variant: 'service-variants',
    local_service: 'locations',
  };
}

module.exports = {
  BRAND_NAME,
  OFFICE_ADDRESS,
  CONTACT,
  serviceHubs,
  serviceVariants,
  localServices,
  locationDefinitions,
  buildPageInventory,
  getIndexablePages,
  getPageFamilies,
  buildMetaTitle,
  buildPageDescription,
  slugify,
};
