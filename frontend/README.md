<div align="center">

# miam - frontend

[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=white)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)](https://vite.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![shadcn/ui](https://img.shields.io/badge/shadcn%2Fui-000000?logo=shadcnui&logoColor=white)](https://ui.shadcn.com/)
[![TanStack Query](https://img.shields.io/badge/TanStack_Query-FF4154?logo=reactquery&logoColor=white)](https://tanstack.com/query)
[![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)

**React frontend of `miam`**

[**Install**](#install) • [**Run**](#run) • [**Test**](#test)

</div>

---

## Install

The only requirement is having Node.js & npm installed - [install with nvm](https://github.com/nvm-sh/nvm#installing-and-updating)

```bash
npm install
```

## Run

- **Option 1 - Docker (recommended)**

    - To launch the full stack, use the [`docker-compose.yml`](../docker-compose.yml) in the root folder.

        ```bash
        cd ..
        docker compose --env-file .env up
        ```

- **Option 2 - Manual**

    - Start the development server:

        ```bash
        npm run dev
        ```

## Test

```bash
npm run test
```
