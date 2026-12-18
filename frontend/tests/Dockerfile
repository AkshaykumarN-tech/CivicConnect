FROM mcr.microsoft.com/playwright:v1.52.0-noble
WORKDIR /suite
RUN npm init -y && npm pkg set type=module && npm install --no-audit --no-fund @playwright/test@1.52.0
COPY *.spec.js playwright.config.js ./
CMD ["npx", "playwright", "test"]
