# RivalWatch — Launch Plan

## What this is
AI-powered competitor page monitoring for indie hackers and small SaaS teams.
You add URLs (pricing pages, feature pages, job listings). We check daily.
When something changes, Claude Haiku explains what changed and why it matters.
No raw diffs. No screenshot noise. Plain English.

## Why this can make money
- JABB Watch charges €39/mo for the same concept and has paying customers
- Visualping's AI features cost $3,000/year — that's the ceiling
- Free tools (Visualping free, changedetection.io self-hosted) give diffs with no interpretation
- Our gap: affordable AI interpretation for people who want signal, not noise

## Pricing (live in the landing page)
| Plan     | Price    | Monitors | Check interval |
|----------|----------|----------|----------------|
| Free     | €0/mo    | 3        | Daily          |
| Starter  | €29/mo   | 10       | Daily          |
| Pro      | €79/mo   | 50       | 6 hours        |

To break even on Claude Haiku costs at 1000 changes/month: ~€2. Margins are very high.

---

## What you need to do (in order)

### 1. Register a domain (30 min)
- rivalwatch.io (check availability) or rivalspy.io, rivalscope.io
- Namecheap or Cloudflare Registrar

### 2. Set up Stripe (1 hour)
- Create account at stripe.com
- Create two Products: "Starter" (€29/mo) and "Pro" (€79/mo)
- Copy the Price IDs (format: price_xxx) into your .env file
- Set up a Stripe webhook pointing to https://yourdomain.com/webhooks/stripe
  - Events to listen for: customer.subscription.created, customer.subscription.deleted

### 3. Deploy (1 hour)
Simplest path: Railway or Render (both have free tiers to start)

```bash
# Copy and fill in the env file
cp .env.example .env
# edit .env with your keys

# Deploy with Docker
docker compose up -d
```

Required env vars:
```
ANTHROPIC_API_KEY=sk-ant-...
STRIPE_SECRET_KEY=sk_live_...
STRIPE_WEBHOOK_SECRET=whsec_...
STRIPE_PRICE_STARTER=price_...
STRIPE_PRICE_PRO=price_...
BASE_URL=https://rivalwatch.io
```

### 4. Point DNS to your server

### 5. Get first 10 users (do this before paid ads)

**Day 1 — Post on Indie Hackers:**
Title: "I built a €29/mo tool that tells you when competitors change pricing (in plain English)"
Include a real example alert vs a raw diff screenshot. Ask for feedback.

**Day 2 — Post on r/SaaS and r/Entrepreneur:**
Same angle. "Stop manually checking competitor pricing pages"

**Day 3 — Post on Hacker News (Show HN):**
"Show HN: RivalWatch — AI summaries when competitors change pricing"
Only do this once you have at least 3 real users or a live demo.

**DM outreach:**
Search Twitter/X for people complaining about:
- "competitor changed pricing"
- "didn't notice competitor"
- "need to watch competitor"
DM them. Don't pitch. Ask if they have this problem. If yes, offer free trial.

### 6. First milestone: €290/mo (10 Starter customers)
At this point, the unit economics work and you have proof of concept.

---

## What is NOT needed to launch
- A dashboard UI (API works, users can use curl or Postman)
- User authentication beyond email
- Multi-user teams
- Any of the 8 other tools built overnight

## Cost to run
- Anthropic API (Claude Haiku): ~€0.002 per change detected. At 500 changes/month: €1
- Hosting: €5-10/month (Railway/Render free tier → paid as you grow)
- Total burn at 0 customers: <€15/month

## Honest risks
1. changedetection.io already has AI summaries — you need to be cheaper and simpler
2. The monitoring category is crowded — positioning matters more than features
3. People might try free and never convert — enforce the 3-monitor limit strictly
