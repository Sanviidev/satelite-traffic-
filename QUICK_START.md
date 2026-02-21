# 🚀 Quick Start: GitHub + Vercel Deployment

## Step 1: Prepare for GitHub

Run the setup script:

**Windows:**
```powershell
.\setup-github.ps1
```

**Or manually:**
```powershell
git init
git add .
git commit -m "Initial commit: Satellite Traffic Dashboard"
```

## Step 2: Create GitHub Repository

1. Go to https://github.com and sign in
2. Click the **"+"** icon (top right) → **"New repository"**
3. Repository name: `satellite-traffic-dashboard`
4. Description: `Real-time satellite traffic monitoring dashboard`
5. Choose **Public** or **Private**
6. ⚠️ **IMPORTANT**: Do NOT check "Add a README file", "Add .gitignore", or "Choose a license" (we already have these)
7. Click **"Create repository"**

## Step 3: Push to GitHub

Copy the commands from GitHub (or use these - replace `YOUR_USERNAME`):

```powershell
git remote add origin https://github.com/YOUR_USERNAME/satellite-traffic-dashboard.git
git branch -M main
git push -u origin main
```

## Step 4: Deploy to Vercel

### Option A: Via Vercel Dashboard (Easiest)

1. Go to https://vercel.com
2. Sign up/Login (use GitHub for easy integration)
3. Click **"Add New..."** → **"Project"**
4. Click **"Import"** next to your `satellite-traffic-dashboard` repository
5. Configure:
   - **Framework Preset**: Other
   - **Root Directory**: `./` (leave as is)
   - **Build Command**: (leave empty)
   - **Output Directory**: (leave empty)
6. Click **"Environment Variables"** and add:
   - `N2YO_API_KEY` = `your_api_key_here` (optional)
   - `DEMO_MODE` = `1` (for demo mode)
7. Click **"Deploy"**
8. Wait for deployment (2-3 minutes)
9. Your app is live! 🎉

### Option B: Via Vercel CLI

```powershell
# Install Vercel CLI
npm install -g vercel

# Login
vercel login

# Deploy (from project directory)
vercel

# Follow prompts, then:
vercel env add N2YO_API_KEY
vercel env add DEMO_MODE
vercel --prod
```

## Step 5: Test Your Deployment

1. Visit your Vercel URL (e.g., `https://your-project.vercel.app`)
2. Check the dashboard loads
3. Test the health endpoint: `https://your-project.vercel.app/health`

## ⚠️ Important Notes

### WebSocket Limitations on Vercel

Vercel's free tier has **limited WebSocket support**. The dashboard will work but real-time updates may be limited.

**For full WebSocket support, use Railway instead:**

1. Go to https://railway.app
2. Sign up with GitHub
3. Click **"New Project"** → **"Deploy from GitHub repo"**
4. Select your repository
5. Add environment variables
6. Railway auto-deploys! (Better WebSocket support)

### Environment Variables

- **N2YO_API_KEY**: Get from https://www.n2yo.com/api/ (free tier available)
- **DEMO_MODE**: Set to `1` for demo mode (works without API key)

## Troubleshooting

### "Module not found" errors
- Make sure `requirements.txt` is in the `backend/` directory
- Vercel should auto-detect and install dependencies

### WebSocket not working
- This is expected on Vercel free tier
- Use Railway or Render for full WebSocket support
- Or upgrade to Vercel Pro

### Static files not loading
- Check that `vercel.json` routes are correct
- Ensure `frontend/` directory exists

## Next Steps

- Update README.md with your deployment URL
- Add a custom domain (optional)
- Set up monitoring/alerts
- Configure CI/CD (GitHub Actions workflow included)

## Need Help?

- Check [DEPLOYMENT.md](DEPLOYMENT.md) for detailed instructions
- Vercel Docs: https://vercel.com/docs
- Railway Docs: https://docs.railway.app
