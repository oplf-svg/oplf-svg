# Luis Orozco

## Silent failures, made visible

A public lab on AWS, Azure and Google Cloud, where nothing counts as proven until a test that could have failed didn't.

Directed and approved by Luis Orozco. Code, tests and texts are written by Claude, an AI agent that proposes its changes under an identity of its own.

[See the site](https://d1uid3ba1puocj.cloudfront.net/)

[Luis Orozco on LinkedIn](https://www.linkedin.com/in/lforozcop/)

## cloud-labs: 6 of its 10 proven claims, as of 1 December 2026

- GitHub signs in to three clouds without a stored cloud key. Limit: Seen with one project, and on Google Cloud not yet with the identity that deploys. The other projects are set up, but have not signed in yet. [The workflow](https://github.com/oplf-svg/cloud-labs/blob/main/.github/workflows/sign-in.yml)
- The read-only identity can look around in the clouds, but it cannot create anything or write state. Limit: One kind of creation is tried on each cloud, not all of them. [The test](https://github.com/oplf-svg/cloud-labs/blob/main/bootstrap/scripts/check_sign_in.py)
- The read-only identity cannot borrow the one that deploys. Limit: Tried on AWS and on Google Cloud. On Azure it does not know the other identities, so it cannot even try. [The test](https://github.com/oplf-svg/cloud-labs/blob/main/bootstrap/scripts/check_sign_in.py)
- A yes typed before the question is on the screen approves nothing. [Pull request 5](https://github.com/oplf-svg/cloud-labs/pull/5)
- Every pull request is searched for private terms, and its log never shows them. Limit: It finds only the terms on a list, and a message typed into the merge box is not covered. [The check](https://github.com/oplf-svg/cloud-labs/blob/main/.github/scripts/blocked_terms.py)
- The recorder on the site behaves the same in React and in Angular, with a keyboard, with less motion and in three languages. [The tests](https://github.com/oplf-svg/cloud-labs/blob/main/site/e2e/recorder.spec.ts)

[All claims, what holds today, and the proof](https://d1uid3ba1puocj.cloudfront.net/proof/)

## Not built yet

16 claims: 4 more of cloud-labs, and all of webhook-platform, event-pipeline-lab, ai-ops-agent and k8s-platform-lab.
