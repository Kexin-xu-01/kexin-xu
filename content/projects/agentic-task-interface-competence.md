# Decomposing task and interface competence in agentic training

An agent can know how to solve a task and still fail because it can't act through the harness it is given. This work splits agentic competence into task competence and interface competence and looks at how each one transfers.

Training on a single harness can make performance on other harnesses collapse. Multi-harness distillation only helps when interface competence is kept. We introduce harness rehearsal, which trains on traces that carry almost no task knowledge but exercise the target interface. Rehearsal and cross-harness task supervision do little on their own but a lot together: on BFCL V3 multi-turn with Qwen3-4B, 8.5% with task supervision alone, 32.5% with rehearsal alone and 58.8% combined. On-policy RL is more robust to single-harness training than distillation is.
