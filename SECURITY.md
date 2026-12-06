# Security and responsible use

## JarProof runs the code you give it

To verify a claim, JarProof loads the JAR on a real JVM and calls the methods named in the
claims file. That means:

- Class static initialisers and the claimed methods **execute with your user's permissions**,
  including file and network access.
- A malicious or broken JAR can do anything that code normally can.

Recommended practice:

- Analyse only JARs you trust, or run JarProof inside a disposable container or VM with no
  credentials and, ideally, no network.
- Treat claims files from other people as code input too: they decide which methods run.
- Each claim runs in its own JVM with a time limit (`--timeout`, default 30 s) and a 256 MB heap,
  which limits runaway calls but is **not** a security sandbox.

## Lawful use

JarProof is for documenting, testing and migrating software **you own, open-source software, or
software you are authorised to analyse**. Do not use it to circumvent licensing, DRM or other
technical protection measures, or to analyse software in breach of its licence or the law.

## Reporting a vulnerability

Please open a [private security advisory](https://github.com/shariquefaizi94-beep/jarproof/security/advisories/new)
rather than a public issue. Include steps to reproduce and the JarProof and Java versions.
