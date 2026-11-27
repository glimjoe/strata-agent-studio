"""Train a tiny autoregressive tool policy using demonstrations and group-relative rewards."""

import copy
import random
from pathlib import Path

WORDS = [
    ("git", ["commit", "branch", "history", "rollback", "snapshot", "revision"]),
    ("knowledge", ["source", "paper", "document", "citation", "research", "index"]),
    ("travel", ["route", "trip", "weather", "hotel", "city", "itinerary"]),
    ("memory", ["remember", "recall", "episode", "note", "preference", "previous"]),
]
LABELS = [k for k, _ in WORDS] + ["verify", "finish"]
VOCAB = [
    "<pad>",
    "<start>",
    "please",
    "inspect",
    "find",
    "review",
    "locate",
    "then",
    "act",
    "evidence",
    "result",
    *[w for _, words in WORDS for w in words],
    *["!" + k for k in LABELS],
]
IDS = {w: i for i, w in enumerate(VOCAB)}


def dataset():
    train = []
    test = []
    for kind, (_, words) in enumerate(WORDS):
        for i, word in enumerate(words):
            for j, verb in enumerate(("inspect", "find", "review", "locate")):
                # Hold out combinations of known verbs and concepts.
                q = ["please", verb, word, "then", "act"]
                (test if (i + j) % 4 == 0 else train).append((q, kind))
    return train, test


def reward(actions, label):
    return (1.0 if actions[0] == label else -1.0) + (
        0.7 if actions[0] == label and actions[1] == 4 else -0.3
    )


def network(torch):
    nn = torch.nn

    class Policy(nn.Module):
        def __init__(self):
            super().__init__()
            self.embedding = nn.Embedding(len(VOCAB), 32)
            self.position = nn.Embedding(12, 32)
            layer = nn.TransformerEncoderLayer(32, 4, 64, dropout=0.0, batch_first=True)
            self.encoder = nn.TransformerEncoder(layer, 1, enable_nested_tensor=False)
            self.head = nn.Linear(32, len(LABELS))

        def forward(self, x):
            mask = torch.triu(
                torch.ones(x.shape[1], x.shape[1], dtype=torch.bool, device=x.device),
                diagonal=1,
            )
            hidden = self.embedding(x) + self.position(
                torch.arange(x.shape[1], device=x.device)
            )
            return self.head(self.encoder(hidden, mask=mask)[:, -1])

    return Policy()


def train(directory, uid, seed, trace):
    try:
        import torch
    except ImportError:
        raise ValueError("训练需要 PyTorch，请安装 requirements-studio.txt") from None
    torch.set_num_threads(2)
    torch.manual_seed(seed)
    rng = random.Random(seed)
    model = network(torch)
    before, held = dataset()
    act_ids = torch.tensor([IDS["!" + k] for k in LABELS])

    def inputs(rows):
        return torch.tensor([[IDS[w] for w in q] + [IDS["<start>"]] for q, _ in rows])

    def rollout(net, x, sample=False):
        steps = []
        logs = []
        for _ in range(2):
            d = torch.distributions.Categorical(logits=net(x))
            a = d.sample() if sample else d.logits.argmax(-1)
            steps.append(a)
            logs.append(d.log_prob(a))
            x = torch.cat([x, act_ids[a, None]], dim=1)
        return torch.stack(steps, 1), torch.stack(logs, 1)

    def scores():
        with torch.no_grad():
            preds = rollout(model, inputs(held))[0].tolist()
        rows = [
            {
                "prompt": " ".join(q),
                "expected": [LABELS[label], "verify"],
                "actions": [LABELS[a] for a in p],
                "reward": round(reward(p, label), 3),
                "pass": p == [label, 4],
            }
            for (q, label), p in zip(held, preds)
        ]
        return {
            "success": sum(r["pass"] for r in rows) / len(rows),
            "mean_reward": sum(r["reward"] for r in rows) / len(rows),
            "cases": rows,
        }

    initial = scores()
    metrics = []
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.006)
    for step in range(24):
        batch = rng.sample(before, 24)
        x = inputs(batch)
        y = torch.tensor([k for q, k in batch])
        logits = model(x)
        second = model(torch.cat([x, act_ids[y, None]], 1))
        loss = (
            torch.nn.functional.cross_entropy(logits, y)
            + torch.nn.functional.cross_entropy(second, torch.full_like(y, 4))
        ) / 2
        optimizer.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimizer.step()
        if step % 4 == 0 or step == 23:
            pt = {
                "stage": "SFT",
                "step": step + 1,
                "loss": round(loss.item(), 4),
                "success": scores()["success"],
            }
            metrics.append(pt)
            trace("训练器", "train.metric", pt)
    supervised = scores()
    ref = copy.deepcopy(model).eval()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.0005)
    for step in range(12):
        batch = rng.sample(before, 8)
        x = inputs(batch).repeat_interleave(6, dim=0)
        with torch.no_grad():
            acts, old = rollout(model, x, True)
            rew = torch.tensor(
                [
                    reward(a, k)
                    for a, k in zip(
                        acts.tolist(), [k for _, k in batch for _ in range(6)]
                    )
                ]
            ).reshape(-1, 6)
            adv = (
                (rew - rew.mean(1, keepdim=True))
                / (rew.std(1, keepdim=True, unbiased=False) + 1e-5)
            ).reshape(-1, 1)
        for _ in range(2):
            seq = x
            new = []
            kls = []
            for i in range(2):
                lp = model(seq).log_softmax(-1)
                with torch.no_grad():
                    rp = ref(seq).log_softmax(-1)
                new.append(lp.gather(1, acts[:, i, None]).squeeze(1))
                kls.append((lp.exp() * (lp - rp)).sum(-1))
                seq = torch.cat([seq, act_ids[acts[:, i], None]], 1)
            ratio = (torch.stack(new, 1) - old).exp()
            loss = (
                -torch.minimum(ratio * adv, ratio.clamp(0.8, 1.2) * adv).mean()
                + 0.02 * torch.stack(kls, 1).mean()
            )
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
        if step % 3 == 0 or step == 11:
            pt = {
                "stage": "GRPO",
                "step": step + 1,
                "loss": round(loss.item(), 4),
                "reward": round(rew.mean().item(), 4),
                "success": scores()["success"],
            }
            metrics.append(pt)
            trace("训练器", "train.metric", pt)
    final = scores()
    folder = Path(directory) / "policies"
    folder.mkdir(exist_ok=True)
    path = folder / (uid + ".pt")
    temp = path.with_suffix(".tmp")
    torch.save({"state": model.state_dict(), "seed": seed, "labels": LABELS}, temp)
    temp.replace(path)
    return {
        "seed": seed,
        "train_size": len(before),
        "test_size": len(held),
        "initial": initial,
        "sft": supervised,
        "grpo": final,
        "metrics": metrics,
        "checkpoint": path.name,
        "parameters": sum(p.numel() for p in model.parameters()),
    }


def predict(directory, rid, text):
    import torch

    saved = torch.load(
        Path(directory) / "policies" / (rid + ".pt"),
        map_location="cpu",
        weights_only=True,
    )
    model = network(torch)
    model.load_state_dict(saved["state"])
    model.eval()
    query = [
        IDS[w] for w in text.lower().split() if w in IDS and not w.startswith("!")
    ][:8] + [IDS["<start>"]]
    x = torch.tensor([query])
    actions = []
    with torch.no_grad():
        hidden = model.embedding(x) + model.position(torch.arange(x.shape[1]))
        mask = torch.ones(x.shape[1], x.shape[1], dtype=torch.bool).triu(1)
        _, attention = model.encoder.layers[0].self_attn(
            hidden, hidden, hidden, attn_mask=mask, need_weights=True
        )
        for _ in range(2):
            a = int(model(x).argmax())
            actions.append(LABELS[a])
            x = torch.cat([x, torch.tensor([[IDS["!" + LABELS[a]]]])], 1)
    return {
        "actions": actions,
        "checkpoint": rid,
        "tokens": [VOCAB[i] for i in query],
        "attention": [
            [round(value, 4) for value in row] for row in attention[0].tolist()
        ],
    }
