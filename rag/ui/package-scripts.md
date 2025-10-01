# NPM Scripts Reference

## Available Commands

### Development

```bash
npm run dev
```
- Starts development server on http://localhost:3000
- Hot module reloading enabled
- TypeScript type checking
- Fast refresh for React components

### Production Build

```bash
npm run build
```
- Creates optimized production build
- Minifies JavaScript and CSS
- Generates static pages
- Type checks all files
- Outputs to `.next/` directory

### Production Server

```bash
npm run start
```
- Starts production server
- Requires `npm run build` first
- Runs on http://localhost:3000
- Serves optimized static files

### Linting

```bash
npm run lint
```
- Runs Next.js ESLint configuration
- Checks for code quality issues
- Reports TypeScript errors

---

## Quick Commands

### Full Workflow

```bash
# Install dependencies (first time only)
npm install

# Start development
npm run dev

# Build for production
npm run build

# Test production build
npm run start
```

### Clean Install

```bash
# Remove existing installation
rm -rf node_modules package-lock.json .next

# Fresh install
npm install
```

### Check Build Size

```bash
npm run build
```

Look for output like:
```
Route (app)                              Size     First Load JS
┌ ○ /                                    26.9 kB         114 kB
```

---

## Environment-Specific Commands

### Use Different Port

```bash
# Development
PORT=3001 npm run dev

# Production
PORT=3001 npm run start
```

### With Debug Logging

```bash
NODE_OPTIONS='--inspect' npm run dev
```

---

## Common Issues

### Port Already in Use

```bash
# Find process using port 3000
lsof -i :3000  # Mac/Linux
netstat -ano | findstr :3000  # Windows

# Kill process or use different port
PORT=3001 npm run dev
```

### Build Errors

```bash
# Clear Next.js cache
rm -rf .next

# Rebuild
npm run build
```

### TypeScript Errors

```bash
# Check all TypeScript files
npx tsc --noEmit

# Generate types
npm run build
```

---

## Package Management

### Update Dependencies

```bash
# Check outdated packages
npm outdated

# Update all to latest
npm update

# Update specific package
npm update next
```

### Add New Package

```bash
# Production dependency
npm install <package-name>

# Development dependency
npm install --save-dev <package-name>
```

### Remove Package

```bash
npm uninstall <package-name>
```

---

## Useful Development Tips

### Clear All Caches

```bash
rm -rf node_modules .next package-lock.json
npm install
npm run dev
```

### Check Bundle Size

```bash
npm run build
```

Then check the "First Load JS" column in the output.

### Type Check Only

```bash
npx tsc --noEmit
```

### Format Code (if Prettier installed)

```bash
npx prettier --write .
```

---

## CI/CD Scripts

### For GitHub Actions

```yaml
- name: Install dependencies
  run: npm ci

- name: Build
  run: npm run build

- name: Test
  run: npm test  # If tests are configured
```

### For Docker

```dockerfile
RUN npm ci --only=production
RUN npm run build
CMD ["npm", "run", "start"]
```
