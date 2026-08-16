// nbody-rust reference solver — Rust stdlib only (no crates.io, offline build).
//
// Velocity-Verlet integration of the Chenciner-Montgomery figure-8
// choreography, streamed as JSONL frames (one flushed line per emitted frame)
// plus a {"event":"done"} sentinel, per the problem contract.
use std::env;
use std::fs::OpenOptions;
use std::io::{BufWriter, Write};

#[derive(Clone, Copy)]
struct Body {
    x: [f64; 3],
    v: [f64; 3],
    m: f64,
}

fn accelerations(bodies: &[Body]) -> Vec<[f64; 3]> {
    let n = bodies.len();
    let mut a = vec![[0.0f64; 3]; n];
    for i in 0..n {
        for j in (i + 1)..n {
            let d = [
                bodies[j].x[0] - bodies[i].x[0],
                bodies[j].x[1] - bodies[i].x[1],
                bodies[j].x[2] - bodies[i].x[2],
            ];
            let r2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
            let inv_r3 = 1.0 / (r2 * r2.sqrt()); // G = 1
            for k in 0..3 {
                let f = d[k] * inv_r3;
                a[i][k] += f * bodies[j].m;
                a[j][k] -= f * bodies[i].m;
            }
        }
    }
    a
}

fn energy(bodies: &[Body]) -> (f64, f64) {
    let mut ke = 0.0;
    for b in bodies {
        let v2 = b.v[0] * b.v[0] + b.v[1] * b.v[1] + b.v[2] * b.v[2];
        ke += 0.5 * b.m * v2;
    }
    let mut pe = 0.0;
    for i in 0..bodies.len() {
        for j in (i + 1)..bodies.len() {
            let dx = bodies[j].x[0] - bodies[i].x[0];
            let dy = bodies[j].x[1] - bodies[i].x[1];
            let dz = bodies[j].x[2] - bodies[i].x[2];
            pe -= bodies[i].m * bodies[j].m / (dx * dx + dy * dy + dz * dz).sqrt();
        }
    }
    (ke, pe)
}

fn frame_line(t: f64, step: u64, bodies: &[Body]) -> String {
    let (ke, pe) = energy(bodies);
    let mut s = String::with_capacity(256);
    s.push_str(&format!("{{\"t\":{t:.9},\"step\":{step},\"bodies\":["));
    for (i, b) in bodies.iter().enumerate() {
        if i > 0 {
            s.push(',');
        }
        s.push_str(&format!("[{:.9},{:.9},{:.9}]", b.x[0], b.x[1], b.x[2]));
    }
    s.push(']');
    s.push_str(&format!(",\"ke\":{ke:.9},\"pe\":{pe:.9},\"e\":{:.9}}}", ke + pe));
    s
}

fn figure8() -> Vec<Body> {
    let x1 = [0.97000436, -0.24308753, 0.0];
    let v1 = [0.4662036850, 0.4323657300, 0.0];
    let v3 = [-0.9324073700, -0.8647314600, 0.0];
    vec![
        Body { x: x1, v: v1, m: 1.0 },
        Body { x: [-x1[0], -x1[1], 0.0], v: v1, m: 1.0 },
        Body { x: [0.0, 0.0, 0.0], v: v3, m: 1.0 },
    ]
}

fn arg_or(args: &[String], name: &str, default: &str) -> String {
    args.windows(2)
        .find(|w| w[0] == name)
        .map(|w| w[1].clone())
        .unwrap_or_else(|| default.to_string())
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let dt: f64 = arg_or(&args, "--dt", "0.001").parse().expect("--dt must be a number");
    let steps: u64 = arg_or(&args, "--steps", "6326").parse().expect("--steps must be an integer");
    let every: u64 = arg_or(&args, "--every", "10").parse().expect("--every must be an integer");
    let out = arg_or(&args, "--out", "stream.jsonl");

    let mut bodies = figure8();
    let mut acc = accelerations(&bodies);

    let file = OpenOptions::new()
        .create(true)
        .write(true)
        .truncate(true)
        .open(&out)
        .unwrap_or_else(|e| panic!("cannot open {out}: {e}"));
    let mut w = BufWriter::new(file);

    let mut t = 0.0f64;
    for step in 0..=steps {
        if step % every == 0 {
            // The flush is the contract: the Godot side polls this file.
            writeln!(w, "{}", frame_line(t, step, &bodies)).unwrap();
            w.flush().unwrap();
        }
        if step == steps {
            break;
        }
        for i in 0..bodies.len() {
            for k in 0..3 {
                bodies[i].v[k] += 0.5 * dt * acc[i][k];
                bodies[i].x[k] += dt * bodies[i].v[k];
            }
        }
        let acc_new = accelerations(&bodies);
        for i in 0..bodies.len() {
            for k in 0..3 {
                bodies[i].v[k] += 0.5 * dt * acc_new[i][k];
            }
        }
        acc = acc_new;
        t += dt;
    }
    writeln!(w, "{{\"t\":{t:.9},\"event\":\"done\"}}").unwrap();
    w.flush().unwrap();
}
