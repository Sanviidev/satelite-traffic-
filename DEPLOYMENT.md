# Deployment Guide

## GitHub Setup

### 1. Initialize Git Repository

```bash
# Navigate to project directory
cd "c:\Users\sanvi sachin shinde\Desktop\satellite traffic dashboard"

# Initialize git (if not already done)
git init

# Add all files
git add .

# Create initial commit
git commit -m "Initial commit: Satellite Traffic Dashboard"
```

### 2. Create GitHub Repository

1. Go to [GitHub](https://github.com) and sign in
2. Click the "+" icon in the top right → "New repository"
3. Name it: `satellite-traffic-dashboard`
4. Choose Public or Private
5. **DO NOT** initialize with README, .gitignore, or license (we already have these)
6. Click "Create repository"

### 3. Push to GitHub

```bash
# Add remote (replace YOUR_USERNAME with your GitHub username)
git remote add origin https://github.com/YOUR_USERNAME/satellite-traffic-dashboard.git

# Rename branch to main (if needed)
git branch -M main

# Push to GitHub
git push -u origin main
```

## Vercel Deployment

### Option 1: Deploy via Vercel Dashboard

1. **Sign up/Login to Vercel**
   - Go to [vercel.com](https://vercel.com)
   - Sign up with GitHub (recommended)

2. **Import Project**
   - Click "Add New..." → "Project"
   - Import your GitHub repository
   - Select the `satellite-traffic-dashboard` repository

3. **Configure Project**
   - **Framework Preset**: Other
   - **Root Directory**: `./` (leave as is)
   - **Build Command**: Leave empty (Vercel will auto-detect)
   - **Output Directory**: Leave empty

4. **Environment Variables**
   - Click "Environment Variables"
   - Add the following:
     - `N2YO_API_KEY`: Your N2YO API key (optional)
     - `DEMO_MODE`: `1` (for demo mode) or `0` (for API mode)

5. **Deploy**
   - Click "Deploy"
   - Wait for deployment to complete
   - Your app will be live at `https://your-project.vercel.app`

### Option 2: Deploy via Vercel CLI

1. **Install Vercel CLI**
   ```bash
   npm install -g vercel
   ```

2. **Login to Vercel**
   ```bash
   vercel login
   ```

3. **Deploy**
   ```bash
   # Navigate to project directory
   cd "c:\Users\sanvi sachin shinde\Desktop\satellite traffic dashboard"
   
   # Deploy
   vercel
   
   # Follow the prompts:
   # - Set up and deploy? Yes
   # - Which scope? Your account
   # - Link to existing project? No
   # - Project name? satellite-traffic-dashboard
   # - Directory? ./
   ```

4. **Set Environment Variables**
   ```bash
   vercel env add N2YO_API_KEY
   vercel env add DEMO_MODE
   ```

5. **Redeploy with Environment Variables**
   ```bash
   vercel --prod
   ```

## Important Notes

### WebSocket Support on Vercel

⚠️ **Note**: Vercel's serverless functions have limitations with WebSockets. For full WebSocket support, you may need to:

1. Use Vercel's Pro plan (which has better WebSocket support)
2. Or use an alternative deployment platform like:
   - Railway
   - Render
   - Fly.io
   - Heroku

### Alternative: Railway Deployment

Railway supports WebSockets natively and is easier for FastAPI apps:

1. Go to [railway.app](https://railway.app)
2. Sign up with GitHub
3. Click "New Project" → "Deploy from GitHub repo"
4. Select your repository
5. Railway will auto-detect Python and install dependencies
6. Add environment variables in Railway dashboard
7. Deploy!

### Environment Variables

Make sure to set these in your deployment platform:

- `N2YO_API_KEY`: Your N2YO API key (get from https://www.n2yo.com/api/)
- `DEMO_MODE`: `1` for demo mode, `0` for real API mode

## Troubleshooting

### WebSocket Issues on Vercel

If WebSockets don't work on Vercel, the dashboard will still function but won't have real-time updates. Consider:
- Using Railway or Render for full WebSocket support
- Implementing polling as a fallback

### Cesium Ion Token

The Cesium Ion token in `frontend/app.js` is already configured. If you need a new one:
1. Sign up at [cesium.com](https://cesium.com)
2. Get your access token
3. Replace the token in `frontend/app.js`

## Post-Deployment

After deployment:
1. Test the dashboard at your deployment URL
2. Check the `/health` endpoint to verify API status
3. Monitor logs for any errors
4. Update README.md with your deployment URL
