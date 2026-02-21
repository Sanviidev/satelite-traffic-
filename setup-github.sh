#!/bin/bash
# Bash script to set up GitHub repository
# Run this script from the project root directory

echo "🚀 Setting up GitHub repository for Satellite Traffic Dashboard"
echo ""

# Check if git is initialized
if [ ! -d .git ]; then
    echo "Initializing git repository..."
    git init
else
    echo "Git repository already initialized"
fi

# Check if .gitignore exists
if [ ! -f .gitignore ]; then
    echo "⚠️  Warning: .gitignore not found!"
else
    echo "✓ .gitignore found"
fi

# Add all files
echo "Adding files to git..."
git add .

# Check if there are changes to commit
if [ -n "$(git status --porcelain)" ]; then
    echo "Creating initial commit..."
    git commit -m "Initial commit: Satellite Traffic Dashboard with collision detection"
    echo "✓ Commit created"
else
    echo "No changes to commit"
fi

echo ""
echo "📋 Next steps:"
echo "1. Go to https://github.com and create a new repository"
echo "2. Name it: satellite-traffic-dashboard"
echo "3. DO NOT initialize with README, .gitignore, or license"
echo "4. Copy the repository URL"
echo ""
echo "Then run these commands (replace YOUR_USERNAME):"
echo "  git remote add origin https://github.com/YOUR_USERNAME/satellite-traffic-dashboard.git"
echo "  git branch -M main"
echo "  git push -u origin main"
echo ""
