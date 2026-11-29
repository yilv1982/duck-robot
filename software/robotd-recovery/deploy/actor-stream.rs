//! Run a local actor on JSON lines from stdin. This executable has no robot IPC.
use ort::{session::Session, value::Tensor};
use std::{error::Error, io::{self, BufRead, Write}};

fn main() -> Result<(), Box<dyn Error>> {
    let path = std::env::args_os().nth(1).ok_or("expected an ONNX actor path")?;
    let mut session = Session::builder()?.with_intra_threads(1)?.commit_from_file(path)?;
    let mut out = io::stdout().lock();
    for line in io::stdin().lock().lines() {
        let obs: Vec<f32> = serde_json::from_str(&line?)?;
        if !obs.iter().all(|v| v.is_finite()) {
            return Err("non-finite observation".into());
        }
        let tensor = Tensor::from_array(([1usize, obs.len()], obs.into_boxed_slice()))?;
        let outputs = session.run(ort::inputs![tensor])?;
        let (shape, values) = outputs[0].try_extract_tensor::<f32>()?;
        if &shape[..] != [1, 14] || !values.iter().all(|v| v.is_finite()) {
            return Err("expected 14 finite actions".into());
        }
        serde_json::to_writer(&mut out, values)?;
        writeln!(out)?;
        out.flush()?;
    }
    Ok(())
}
