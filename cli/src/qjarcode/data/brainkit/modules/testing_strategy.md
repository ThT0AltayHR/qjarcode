# Testing strategy

Choose the narrowest test that gives meaningful evidence, then expand based on risk. Levels: static checks, lint/type checks, unit, component, integration, contract, end-to-end, device/browser matrix, performance, security and production health checks.

For each test, specify setup, input, expected behavior, observed behavior and result. Avoid tests that only mirror implementation details. Include negative cases, boundary conditions, permissions, network failures and regressions. Do not weaken or delete tests merely to make the suite green without understanding why they fail.
