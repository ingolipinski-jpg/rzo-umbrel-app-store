//! Direct Core 32 mining IPC. No SV2 protocol roles or translator.
use super::*;
use bitcoin_capnp_types::{
    capnp, capnp_rpc::{RpcSystem, twoparty, rpc_twoparty_capnp},
    init_capnp::init::Client as Init,
    mining_capnp::{block_template::Client as NativeTemplate, mining::Client as Mining},
    proxy_capnp::{thread::Client as CoreThread, thread_map::Client as ThreadMap},
};
use tokio::{net::UnixStream, sync::oneshot, task::LocalSet};
use tokio_util::compat::{TokioAsyncReadCompatExt, TokioAsyncWriteCompatExt};

const FEE_THRESHOLD: i64 = 20_000;
const MIN_FEE_INTERVAL: Duration = Duration::from_secs(20);
const MAX_MONEY: i64 = 2_100_000_000_000_000;
const RETAIN: usize = 32;
const MAX_BLOCK_BYTES: usize = 8 * 1024 * 1024;

#[derive(Clone, Copy)]
struct IpcHealth { observed: Instant, epoch: u64, height: u64, template_id: u64 }
static HEALTH: Mutex<Option<IpcHealth>> = Mutex::new(None);
fn observe(height:u64,template_id:u64) {
    let epoch=SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default().as_secs();
    *HEALTH.lock()=Some(IpcHealth{observed:Instant::now(),epoch,height,template_id});
}
pub(crate) fn status() -> serde_json::Value {
    let h=*HEALTH.lock();
    let fresh=h.is_some_and(|v| v.observed.elapsed() <= Duration::from_secs(30));
    json!({"state":if fresh {"confirmed"} else {"unknown"},"source":"native-ipc",
        "detail":if fresh {"Direct native Core IPC"} else {"No fresh native IPC response"},
        "checked_at":h.map(|v|v.epoch),"last_success_at":h.map(|v|v.epoch),
        "last_blockheight":h.map(|v|v.height),"template_id":h.map(|v|v.template_id),
        "template_min_gain_sat":FEE_THRESHOLD,"template_min_interval_secs":MIN_FEE_INTERVAL.as_secs()})
}


#[derive(Clone, Debug, PartialEq, Eq)]
pub(crate) struct NativeCoinbase {
    pub id: u64,
    pub version: i32,
    pub sequence: u32,
    pub lock_time: u32,
    pub prefix: Vec<u8>,
    pub required_outputs: Vec<TxOut>,
    pub witness: Vec<u8>,
}

#[derive(Debug)]
pub(crate) enum SubmitOutcome { Accepted, Duplicate, Rejected(String), Unavailable(String) }
struct SubmitRequest {
    id: u64, block: Block, reply: oneshot::Sender<SubmitOutcome>,
}
static SUBMIT: OnceLock<mpsc::Sender<SubmitRequest>> = OnceLock::new();

pub(crate) async fn submit(id: u64, block: Block) -> SubmitOutcome {
    let Some(tx) = SUBMIT.get() else { return SubmitOutcome::Unavailable("IPC not running".into()) };
    let (reply, rx) = oneshot::channel();
    if timeout(Duration::from_secs(1), tx.send(SubmitRequest { id, block, reply })).await
        .ok().and_then(|r| r.ok()).is_none() {
        return SubmitOutcome::Unavailable("IPC submit queue unavailable".into())
    }
    match timeout(Duration::from_secs(4), rx).await {
        Ok(Ok(outcome)) => outcome,
        _ => SubmitOutcome::Unavailable("IPC submit outcome unknown".into()),
    }
}

pub(crate) async fn start(socket: String, cancel: CancellationToken) -> Result<watch::Receiver<Arc<BlockTemplate>>> {
    let (ready, rx) = oneshot::channel();
    let (tx, submits) = mpsc::channel(16);
    ensure!(SUBMIT.set(tx).is_ok(), "native IPC already started");
    let worker_cancel = cancel.clone();
    std::thread::Builder::new().name("rzo-direct-ipc".into()).spawn(move || {
        let rt = tokio::runtime::Builder::new_current_thread().enable_all().build();
        match rt {
            Ok(rt) => {
                let local = LocalSet::new();
                let result = local.block_on(&rt, run(socket, worker_cancel.clone(), ready, submits));
                if let Err(e) = result { error!("Direct IPC failed: {e:#}"); }
            }
            Err(e) => error!("Direct IPC runtime failed: {e}"),
        }
        *HEALTH.lock()=None;
        worker_cancel.cancel();
    })?;
    timeout(Duration::from_secs(30), rx).await.context("IPC initialization timed out")?
        .context("IPC initialization failed")
}

async fn core_thread(map: &ThreadMap) -> Result<CoreThread> {
    Ok(map.make_thread_request().send().promise.await?.get()?.get_result()?)
}
async fn connect(socket: &str) -> Result<(Mining, CoreThread, CoreThread)> {
    let stream = UnixStream::connect(socket).await?;
    let (r,w) = stream.into_split();
    let network = Box::new(twoparty::VatNetwork::new(r.compat(), w.compat_write(), rpc_twoparty_capnp::Side::Client, Default::default()));
    let mut system = RpcSystem::new(network, None);
    let init: Init = system.bootstrap(rpc_twoparty_capnp::Side::Server);
    tokio::task::spawn_local(system);
    let response = init.construct_request().send().promise.await?;
    let map = response.get()?.get_thread_map()?;
    let thread = core_thread(&map).await?;
    let wait = core_thread(&map).await?;
    let mut req = init.make_mining_request();
    req.get().get_context()?.set_thread(thread.clone());
    let mining = req.send().promise.await?.get()?.get_result()?;
    Ok((mining, thread, wait))
}

fn decode_height(p: &[u8]) -> Result<u64> {
    let op = *p.first().context("missing BIP34 prefix")?;
    if (0x51..=0x60).contains(&op) { return Ok((op-0x50) as u64); }
    let len = op as usize;
    ensure!((1..=5).contains(&len) && p.len() > len, "invalid BIP34 height");
    let b=&p[1..=len];
    ensure!(b[len-1] & 0x80 == 0, "negative BIP34 height");
    ensure!(b[len-1] != 0 || (len > 1 && b[len-2]&0x80 != 0), "nonminimal BIP34 height");
    let height=b.iter().enumerate().fold(0u64,|v,(i,b)| v|((*b as u64)<<(8*i)));
    ensure!(height > 0 && height <= i32::MAX as u64, "invalid BIP34 height");
    Ok(height)
}

async fn snapshot(client: &NativeTemplate, thread: &CoreThread, id: u64) -> Result<BlockTemplate> {
    let mut req=client.get_block_request();
    req.get().get_context()?.set_thread(thread.clone());
    let response=req.send().promise.await?;
    let bytes=response.get()?.get_result()?;
    ensure!(bytes.len() <= MAX_BLOCK_BYTES,"native block exceeds size bound");
    let block: Block=consensus::deserialize(bytes)?;
    ensure!(!block.txdata.is_empty() && block.txdata[0].is_coinbase() && block.txdata.iter().skip(1).all(|t|!t.is_coinbase()),"invalid native block transaction layout");
    let mut req=client.get_coinbase_tx_request();
    req.get().get_context()?.set_thread(thread.clone());
    let response=req.send().promise.await?;
    let c=response.get()?.get_result()?;
    let prefix=c.get_script_sig_prefix()?.to_vec();
    let height=decode_height(&prefix)?;
    let reward=u64::try_from(c.get_block_reward_remaining())?;
    ensure!(reward <= MAX_MONEY as u64,"native reward out of range");
    let witness=c.get_witness()?.to_vec();
    ensure!(witness.is_empty() || witness.len()==32,"unexpected coinbase witness");
    let required_outputs=c.get_required_outputs()?.iter().map(|b| Ok(consensus::deserialize::<TxOut>(b?)?)).collect::<Result<Vec<_>>>()?;
    let transactions=block.txdata.into_iter().skip(1).map(|transaction| crate::block_template::TemplateTransaction{txid:transaction.compute_txid(),transaction}).collect::<Vec<_>>();
    let mut ids=HashSet::new();
    ensure!(transactions.iter().all(|t|ids.insert(t.txid)),"duplicate native transaction ID");
    let merkle_branches=stratum::merkle_branches(transactions.iter().map(|t|t.txid).collect());
    let mut req=client.get_coinbase_merkle_path_request();
    req.get().get_context()?.set_thread(thread.clone());
    let response=req.send().promise.await?;
    let expected=response.get()?.get_result()?;
    ensure!(expected.len() as usize==merkle_branches.len(),"native merkle path length mismatch");
    for (a,b) in expected.iter().zip(&merkle_branches) {
        let a:[u8;32]=a?.try_into().map_err(|_|anyhow!("invalid native merkle branch"))?;
        ensure!(MerkleNode::from_byte_array(a)==*b,"native merkle branch mismatch");
    }
    Ok(BlockTemplate{
        bits:Nbits::from(block.header.bits),previous_block_hash:block.header.prev_blockhash,
        current_time:Ntime::from(block.header.time),height,version:Version::from(block.header.version),
        transactions,default_witness_commitment:ScriptBuf::new(),coinbaseaux:BTreeMap::new(),
        coinbase_value:Amount::from_sat(reward),merkle_branches,
        native:Some(NativeCoinbase{id,version:c.get_version() as i32,sequence:c.get_sequence(),lock_time:c.get_lock_time(),prefix,required_outputs,witness}),
    })
}

pub(crate) fn build_coinbase(native: &NativeCoinbase, address: &Address, enonce1: &Extranonce, enonce2_size: usize, reward: Amount) -> Result<(String,String)> {
    let mut script=native.prefix.clone();
    let prefix_len=script.len();
    script.extend_from_slice(enonce1.as_bytes());
    script.resize(script.len()+enonce2_size,0);
    script.extend_from_slice(b"|RZO|");
    ensure!((2..=100).contains(&script.len()),"native coinbase scriptSig length out of range");
    let offset=4+1+36+VarInt(script.len() as u64).size()+prefix_len;
    let mut outputs=vec![TxOut{value:reward,script_pubkey:address.script_pubkey()}];
    outputs.extend(native.required_outputs.clone());
    let tx=Transaction{version:bitcoin::transaction::Version::non_standard(native.version),lock_time:LockTime::from_consensus(native.lock_time),input:vec![TxIn{previous_output:OutPoint::null(),script_sig:ScriptBuf::from_bytes(script),sequence:Sequence::from_consensus(native.sequence),witness:Witness::new()}],output:outputs};
    let raw=consensus::serialize(&tx);
    let end=offset+enonce1.len()+enonce2_size;
    ensure!(end<=raw.len(),"coinbase extranonce offset out of range");
    Ok((hex::encode(&raw[..offset]),hex::encode(&raw[end..])))
}

async fn submit_native(client: NativeTemplate, thread: CoreThread, block: Block) -> SubmitOutcome {
    let result: Result<SubmitOutcome> = async {
        let mut req=client.submit_solution_request();
        { let mut p=req.get();
          p.set_version(block.header.version.to_consensus() as u32);
          p.set_timestamp(block.header.time); p.set_nonce(block.header.nonce);
          p.set_coinbase(&consensus::serialize(&block.txdata[0]));
          p.get_context()?.set_thread(thread); }
        let response=timeout(Duration::from_secs(3), req.send().promise).await??;
        let r=response.get()?;
        if r.get_result() { info!("Core native IPC accepted block {}", block.block_hash()); return Ok(SubmitOutcome::Accepted) }
        let reason=r.get_reason().ok().and_then(|s|s.to_str().ok()).unwrap_or("unknown").to_string();
        Ok(if reason=="duplicate" {SubmitOutcome::Duplicate} else {SubmitOutcome::Rejected(reason)})
    }.await;
    result.unwrap_or_else(|e|SubmitOutcome::Unavailable(e.to_string()))
}

async fn run(socket:String,cancel:CancellationToken,ready:oneshot::Sender<watch::Receiver<Arc<BlockTemplate>>>,mut submits:mpsc::Receiver<SubmitRequest>) -> Result<()> {
    let (mining,thread,wait)=timeout(Duration::from_secs(15),connect(&socket)).await??;
    let mut req=mining.create_new_block_request();
    { let mut p=req.get(); p.reborrow().get_context()?.set_thread(thread.clone()); let mut o=p.get_options()?;
      o.set_use_mempool(true);o.set_block_reserved_weight(4000);o.set_coinbase_output_max_additional_sigops(4); }
    let response=timeout(Duration::from_secs(15),req.send().promise).await??;
    let mut current=response.get()?.get_result()?;
    let mut id=1u64;
    let initial=Arc::new(timeout(Duration::from_secs(5),snapshot(&current,&thread,id)).await??);
    observe(initial.height,id);
    info!(height=initial.height,template_id=id,"Direct native IPC initial template");
    let (tx,rx)=watch::channel(initial);
    ready.send(rx).map_err(|_|anyhow!("pool startup cancelled"))?;
    let mut retained=VecDeque::from([(id,current.clone())]);
    let mut last_publish=Instant::now();
    loop {
        let mut req=current.wait_next_request();
        let remaining=MIN_FEE_INTERVAL.saturating_sub(last_publish.elapsed());
        { let mut p=req.get();p.reborrow().get_context()?.set_thread(wait.clone());let mut o=p.get_options()?;
          o.set_fee_threshold(if remaining.is_zero(){FEE_THRESHOLD}else{MAX_MONEY});
          o.set_timeout(if remaining.is_zero(){10000.0}else{(remaining.as_secs_f64()*1000.0).clamp(1.0,10000.0)}); }
        let promise=timeout(Duration::from_secs(15),req.send().promise);
        tokio::pin!(promise);
        let response=loop {
            tokio::select!{
                _=cancel.cancelled()=>return Ok(()),
                result=&mut promise=>break result??,
                msg=submits.recv()=>{
                    let Some(msg)=msg else{return Ok(())};
                    let handle=retained.iter().find(|(k,_)|*k==msg.id).map(|(_,h)|h.clone());
                    let result=if let Some(h)=handle {submit_native(h,thread.clone(),msg.block).await}
                    else {SubmitOutcome::Unavailable("native template retired; exact RPC candidate available".into())};
                    let _=msg.reply.send(result);
                }
            }
        };
        observe(tx.borrow().height,id);
        let next=match response.get()?.get_result() {
            Ok(next)=>next,
            Err(e) if e.kind==capnp::ErrorKind::MessageContainsNullCapabilityPointer=>continue,
            Err(e)=>return Err(e.into())
        };
        id=id.checked_add(1).context("template ID exhausted")?;
        let new=Arc::new(timeout(Duration::from_secs(5),snapshot(&next,&thread,id)).await??);
        let chain_tip=new.previous_block_hash!=tx.borrow().previous_block_hash;
        ensure!(chain_tip || last_publish.elapsed()>=MIN_FEE_INTERVAL, "unexpected early fee template");
        tracing::info!(height=new.height,template_id=id,chain_tip,"Direct native IPC template");
        observe(new.height,id);
        tx.send_replace(new);
        last_publish=Instant::now();
        current=next;
        retained.push_back((id,current.clone()));
        while retained.len()>RETAIN {
            if let Some((_,old))=retained.pop_front(){
                let mut destroy=old.destroy_request();destroy.get().get_context()?.set_thread(thread.clone());
                timeout(Duration::from_secs(3),destroy.send().promise).await??;
            }
        }
    }
}

