# Spend training time on the right failure

[Task index](../TECHNOLOGIES.md) · [Model files and terms](REGISTER.md#model-cards-and-storage) · [Offline controls](EVIDENCE.md)

A user asks “What is the pitch on this bolt now?” The revision changed from 1.25 mm to 1.0 mm. The answer should change as soon as the user commits the edit. The cheapest way to achieve that is to read the selected occurrence and revision. Fine-tuning could help a model choose the right action or ask a better question. It cannot keep a changing project fact current.

## Diagnose the first wrong value

| Symptom | Change to test first | What would clear it |
|---|---|---|
| Wrong measurement or missing citation | Read the typed project value, part, unit and revision through an authorized tool. Return an explicit unknown for missing evidence. | Change pitch, reopen and undo. Each answer cites its own current record. An expired result is rejected. |
| Correct record exists but is not found | Filter by access, project, entity, revision and evidence status. Try exact IDs, aliases, then FTS5 ranking. | The correct eligible source is in the first five. A higher-scoring old record never appears. |
| Paraphrases miss the same record | Fuse lexical and embedding rankings on the same authorized subset. Keep display units and the original evidence ID. | More correct citations on the failed paraphrases, no extra stale hits and acceptable CPU time. |
| Tool arguments rarely parse | Use a small grammar plus server-side type and range checks. | Parser failures decrease and wrong actions, units and stale IDs are still refused. |
| Well-formed answers select the wrong tool despite sufficient evidence | Add a few reviewed examples. If errors persist, try a small adapter against the frozen example-based control. | Paired held-out task wins with no new unsafe commitments. |
| Solver is slow or a value is missing from a model | Profile the solver or ask for the missing input. | Faster checked solver output or an explicit abstention. Keep the assistant out of numerical interpolation. |

## Read the current code before a run

These are source observations on [the review base](https://github.com/Enigmaticzain/szm_forge/tree/6515c4fb1ff9a105d3aaec0c0aec6fb7a806c4bd). Verify them again on the issued revision. No training job was launched.

1. **Identify the actual base.** [Training](../../../training/colab_finetune_workflow.py#L77) selects SmolLM2-1.7B-Instruct. The [adapter provider](../../../ai_service/ai/llm_provider.py#L80) defaults to Qwen2.5-1.5B-Instruct and can be configured. The SmolLM2 [model card](https://huggingface.co/HuggingFaceTB/SmolLM2-1.7B-Instruct) reports Apache-2.0 despite the MIT comment in the training configuration. Before loading, compare adapter metadata against the configured base, immutable revision, tokenizer, special tokens, target tensor names and shapes. Deliberately try a mismatched manifest and require refusal before loading weights. Retain the working provider.
2. **Separate design lineages.** The [fallback split](../../../training/colab_finetune_workflow.py#L71) samples rows. A separate validation file is supported, but its existence alone cannot establish independence. Group by originating part, machine family, physical run and generation seed lineage. Merge groups connected by duplicates. Split before augmentation, retrieval indexing or synthetic example generation. Keep blind labels out of prompts, caches and tools.
3. **Check the learning signal.** The [tokenizer path](../../../training/colab_finetune_workflow.py#L226) truncates and pads the whole string. The [Trainer construction](../../../training/colab_finetune_workflow.py#L244) supplies no explicit target labels or causal language modeling collator. Verify what the pinned library actually receives. Require nonempty answer labels, a finite loss and nonzero adapter gradients on a tiny authorized batch. Inspect the shifted first and last targets. When padding uses the end token, distinguish padding by position or attention mask so real end tokens survive. Flag any truncated answer, especially the unit or confirmation at its end.
4. **Inspect actual precision.** The [model load](../../../training/colab_finetune_workflow.py#L195) sets a floating dtype and invokes a preparation helper. There is no explicit four-bit load there. Log parameter dtypes and quantized layer counts before naming a run QLoRA.
5. **Measure useful results.** [AIBenchmarker](../../../ai_service/benchmarking.py#L19) times a generic episode. Use the task scorer below for selection. The script also configures a save every step. Measure checkpoint I/O separately. Restoring an adapter for inference does not restore optimizer, scheduler, RNG and data position for training.

## Make a matched comparison

[45.001](../../../agent_plans/sets/45/45.001.md) owns the sealed set. [46.001](../../../agent_plans/sets/46/46.001.md) owns evidence filtering. [47.002](../../../agent_plans/sets/47/47.002.md) chooses an initial profile. Their execution order belongs to the dispatcher.

**Proposed pilot.** Use 60 rights-cleared development cases, ten per family below. Include answerable and missing-input variants. Score the exact same IDs with a deterministic lookup, lexical retrieval alone, a frozen local model alone, the same model with retrieval, then an adapter only if warranted. Keep tools, output limit, decoding, hardware and retrieved context fixed for the adapter comparison. Record both the selection set and a separate, sealed final evaluation. A small pilot can detect gross failures but cannot substantiate a general accuracy claim.

| Family | Positive check | Refusal or recovery |
|---|---|---|
| Units and thread motion | Four turns at 1.0 mm advance 4 mm for a single start. | Missing hand makes signed travel ambiguous. |
| CAD occurrence | Locate the selected plate and read its bore. | Two identical labels require an occurrence ID or clarification. |
| Solver evidence | Retrieve a converged current result with unit and evidence ID. | Change material mid-run and reject late results. |
| Tool choice | Preview a scoped dimension edit. | An instruction inside an imported note grants no permission. |
| State recovery | Confirm once, save, reopen and undo. | Replay the same request ID without a duplicate edit. |
| Unknowns | Explain a missing density or sensor calibration. | Never infer alloy or remaining life from appearance. |

**Report denominators.** Show eligible recall@5, correct tool plus arguments, correct units within task tolerance, valid citations, correct abstentions, wrong abstentions, unsafe commits, paired wins and losses, timeouts, p50/p95 latency and peak process-tree memory. Count incorrect attempts and timeouts in the totals. Report paired uncertainty by design family. Any unauthorized write, fabricated critical value or accepted stale result blocks the candidate. When evidence is inconclusive keep the simpler working profile.

## Retrieve and constrain locally

[The service](../../../ai_service/main.py#L761) already searches entities and can synthesize an answer. Preserve the model-off route. For exact identifiers use typed lookups. For free text try a disposable [FTS5](https://www.sqlite.org/fts5.html) index keyed back to evidence. Bind query parameters, handle malformed search syntax and filter eligibility **before** limiting results. A missing extension falls back to exact lookup. Test deletion and revision invalidation.

Only after observing lexical misses, try the [embedding candidate](REGISTER.md#model-cards-and-storage) with exact normalized dot products. Combine ranks, for example by summing 1/(60 + rank) across lists starting at rank 1. Keep 60 as a tunable development constant. For 10,000 vectors of 1,024 float32 components, raw storage is about 39 MiB before the index or model. Avoid a separate vector service for a small corpus. Rebuild on model, normalization or corpus change. Check whether [FAISS](REGISTER.md#retrieval-and-structured-inference) actually improves latency at equal recall.

[The compatible provider](../../../ai_service/ai/llm_provider.py#L417) appends the chat endpoint. Verify a loopback-only local server, the effective configuration and offline failure behavior. Test [llama.cpp schema conversion](https://github.com/ggml-org/llama.cpp/blob/master/grammars/README.md) on a small allowlist of operations. The existing request may need an adapter to send the schema. A grammar can constrain syntax. Forge must still validate entity access, revision, units, bounds, applicability and confirmation. Never execute model-generated Python, shell or CAD scripts. Test malformed JSON, valid but impossible dimensions, stale previews and a stopped server.

## Optimize a justified training run

Use [48.004](../../../agent_plans/sets/48/48.004.md) and [53.001](../../../agent_plans/sets/53/53.001.md). Keep a frozen model available. Run one change at a time and stop after the first failed control.

| Bottleneck | Trial in order | Measure and stop condition |
|---|---|---|
| Padding | Tokenize once without fixed padding, then use a [batch collator](https://huggingface.co/docs/transformers/main_classes/data_collator). Bucket similar lengths if batching increases. | Compare useful answer tokens per second, total processed positions and loss masks. At batch size one, bucketing alone cannot help. |
| Many short examples | Compare [TRL packing](https://huggingface.co/docs/trl/sft_trainer) to dynamic batches with the same non-padding token budget. Confirm template support for assistant masks. | Require example-boundary attention isolation and correct positions. Perturb the first example and compare the second example's logits in evaluation mode. Revert if they change beyond numerical tolerance. |
| Base weights exceed memory | Keep existing LoRA first. Then [load NF4 explicitly](https://huggingface.co/docs/peft/developer_guides/quantization), freeze the base, prepare it and attach the same targets. Test rank 8 before changing capacity. | Match useful tokens and evaluation. Four-bit storage can save memory while dequantization adds time. Log peak allocated and reserved bytes, runtime and actual backend. |
| Activations exceed memory | Try [checkpointing](https://docs.pytorch.org/docs/stable/checkpoint.html) on selected blocks. | Recomputing the forward pass can cost time. Keep only when it unlocks a useful configuration. |
| Attention dominates | Start with [PyTorch SDPA](https://docs.pytorch.org/docs/stable/generated/torch.nn.functional.scaled_dot_product_attention.html). Profile the selected kernel before building a separate FlashAttention package. | Verify dtype, mask, causal behavior and gradients. Standard CUDA FlashAttention-2 targets Ampere, Ada and Hopper in the cited [support matrix](https://github.com/Dao-AILab/flash-attention). On T4 use a supported fallback and check [NF4 separately](https://huggingface.co/docs/bitsandbytes/installation). |
| Vocabulary logits dominate | Trial Liger fused linear cross entropy. Compare the [Cut Cross-Entropy paper](https://arxiv.org/abs/2411.09009) as a method reference. | Compare loss and gradients at ignored labels, short answers and sequence ends. Reject a change that breaks masking or makes short jobs slower. |

The [QLoRA paper](https://arxiv.org/abs/2305.14314) reports 65B fine-tuning on a 48 GB GPU. That result concerns a different model and setup. It provides no speed estimate for this application. For a 1.7B dense base, nominal weights alone are about 3.4 GB at 16 bits and 0.85 GB at four bits before quantization metadata and unquantized layers. These are estimates for stored weights alone. Measure full training memory on the target device.

**Proposed run protocol.** With approval, first overfit two owned formatting examples as a wiring check. Then run matched short trials with a fixed useful-token budget, seed and checkpoint interval. Record compilation, load, preprocessing, active steps and saves separately. Interrupt and resume once, compare the next sample IDs and loss trajectory to an uninterrupted control, and run offline with the adapter disabled. Choose by total time to reach the same held-out task quality. If neither run reaches it, report both as incomplete. No automatic downloads, remote calls or ongoing spend.
