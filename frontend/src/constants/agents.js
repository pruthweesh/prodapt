/**
 * Canonical 10 business-analysis agents matching backend/app/orchestration/registry.py.
 * AI Copilot is intentionally excluded (separate Phase 12 feature).
 */
export const PRODUCT_TYPES = [
  {
    value: 'HARD',
    label: 'Hard Product (Physical)',
    description: 'Physical consumer goods, packaged food, beverages, apparel, or FMCG items.',
  },
  {
    value: 'SOFT',
    label: 'Soft Product (Digital)',
    description: 'Apps, SaaS platforms, digital services, or software products.',
  },
  {
    value: 'IDEA',
    label: 'Idea Stage (Pre-Product)',
    description: 'Early-stage product concepts undergoing regional market validation.',
  },
]

export const PIPELINE_AGENTS = [
  {
    id: 'product_profiler',
    label: 'Product Profiler',
    stage: 1,
    mandatory: true,
    parallelGroup: null,
    dependencies: [],
    description: 'Profiles product identity, ingredients/materials, positioning, and expansion readiness.',
  },
  {
    id: 'location_recommender',
    label: 'Location Recommender',
    stage: 2,
    mandatory: true,
    parallelGroup: null,
    dependencies: ['product_profiler'],
    description: 'Evaluates and ranks approved Indian states using weighted multi-criteria scoring.',
  },
  {
    id: 'cultural_analyst',
    label: 'Cultural Analyst',
    stage: 3,
    mandatory: false,
    parallelGroup: 'stage_3_parallel',
    dependencies: ['product_profiler', 'location_recommender'],
    description: 'Assesses cultural, dietary, linguistic, and seasonal compatibility.',
  },
  {
    id: 'geo_intelligence',
    label: 'Geo-Intelligence',
    stage: 3,
    mandatory: false,
    parallelGroup: 'stage_3_parallel',
    dependencies: ['product_profiler', 'location_recommender'],
    description: 'Evaluates geographic, retail, logistics, and coordinate-backed suitability.',
  },
  {
    id: 'success_analog_advisor',
    label: 'Success-Analog Advisor',
    stage: 4,
    mandatory: false,
    parallelGroup: null,
    dependencies: ['product_profiler', 'location_recommender', 'cultural_analyst'],
    description: 'Retrieves and scores historical market-expansion analogs from KB-B.',
  },
  {
    id: 'creative_modifier',
    label: 'Creative Modifier',
    stage: 5,
    mandatory: false,
    parallelGroup: null,
    dependencies: ['product_profiler', 'cultural_analyst', 'success_analog_advisor'],
    description: 'Generates localized messaging, packaging copy, and regional positioning.',
  },
  {
    id: 'visual_adaptation',
    label: 'Visual Adaptation',
    stage: 6,
    mandatory: false,
    parallelGroup: null,
    dependencies: ['product_profiler', 'location_recommender', 'cultural_analyst', 'creative_modifier'],
    description: 'Recommends visual packaging, color palette, typography, and imagery adaptations.',
  },
  {
    id: 'compliance_validator',
    label: 'Compliance Validator',
    stage: 7,
    mandatory: false,
    parallelGroup: 'stage_7_parallel',
    dependencies: ['product_profiler', 'creative_modifier', 'visual_adaptation'],
    description: 'Screens product claims, labeling, and regulatory obligations against KB-A.',
  },
  {
    id: 'risk_simulator',
    label: 'Risk Simulator',
    stage: 7,
    mandatory: false,
    parallelGroup: 'stage_7_parallel',
    dependencies: [
      'product_profiler',
      'cultural_analyst',
      'geo_intelligence',
      'success_analog_advisor',
      'creative_modifier',
      'visual_adaptation',
    ],
    description: 'Models launch risks, ordinal severity levels, and mitigation scenarios.',
  },
  {
    id: 'business_growth_optimizer',
    label: 'Business Growth Optimizer',
    stage: 8,
    mandatory: false,
    parallelGroup: null,
    dependencies: [
      'product_profiler',
      'location_recommender',
      'cultural_analyst',
      'geo_intelligence',
      'success_analog_advisor',
      'creative_modifier',
      'visual_adaptation',
      'compliance_validator',
      'risk_simulator',
    ],
    description: 'Synthesizes pricing, unit economics, distribution channels, and GTM recommendations.',
  },
]

export const AGENT_MAP = Object.fromEntries(PIPELINE_AGENTS.map((a) => [a.id, a]))

export const TERMINAL_JOB_STATUSES = new Set(['COMPLETED', 'FAILED', 'CANCELLED'])

export const APPROVED_MVP_STATES = ['Karnataka', 'Kerala', 'Telangana']

export const EXPANDED_INDIAN_STATES = [
  'Karnataka',
  'Kerala',
  'Telangana',
  'Maharashtra',
  'Tamil Nadu',
  'Gujarat',
  'Rajasthan',
  'Uttar Pradesh',
  'West Bengal',
  'Delhi',
  'Andhra Pradesh',
  'Punjab',
  'Haryana',
  'Madhya Pradesh',
  'Bihar',
  'Odisha',
  'Assam',
  'Goa',
]

export const CATEGORY_SUGGESTIONS = [
  'Packaged Food & Beverages',
  'Clothing & Apparel',
  'Electronics & Gadgets',
  'Beauty & Personal Care',
  'Home & Kitchen',
  'Health & Wellness',
  'Consumer Goods',
  'SaaS / Software',
]
