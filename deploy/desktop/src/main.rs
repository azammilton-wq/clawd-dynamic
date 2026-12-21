//! OpenDuet.exe: one window for the portable folder.
//!
//! It starts `bin\bun.exe deploy\local\start.ts` beside it with no console
//! window, shows a start page until the launcher prints the signed-in address,
//! then opens OpenDuet there. Closing the window asks the launcher to stop, so
//! the database shuts down cleanly. Nothing is installed and no administrator
//! rights are needed: WebView2 ships with Windows 11, and the window keeps its
//! browser data in `data\webview` inside the folder.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs::{self, OpenOptions};
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdin, Command, Stdio};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::{Duration, Instant};

use tauri::webview::NewWindowResponse;
use tauri::{Manager, Url, WebviewUrl, WebviewWindow, WebviewWindowBuilder, WindowEvent};

/// How long the launcher gets to stop the service and the database.
const STOP_WAIT: Duration = Duration::from_secs(25);
/// Lines of launcher output kept to show when the start fails.
const TAIL_LINES: usize = 40;

struct Launcher {
    child: Option<Child>,
    stdin: Option<ChildStdin>,
}

type Shared = Arc<Mutex<Launcher>>;

fn folder() -> PathBuf {
    std::env::current_exe()
        .ok()
        .and_then(|exe| exe.parent().map(Path::to_path_buf))
        .unwrap_or_else(|| PathBuf::from("."))
}

/// The data folder, as the launcher picks it.
fn data_dir(root: &Path) -> PathBuf {
    std::env::var_os("OPENDUET_HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|| root.join("data"))
}

/// Only OpenDuet's own pages open in the window; other links go to the browser.
fn local(url: &Url) -> bool {
    match url.scheme() {
        "tauri" | "about" | "blob" | "data" => true,
        "http" | "https" => matches!(
            url.host_str(),
            Some("localhost" | "127.0.0.1" | "tauri.localhost")
        ),
        _ => false,
    }
}

fn js_string(text: &str) -> String {
    serde_json::to_string(text).unwrap_or_else(|_| "\"\"".into())
}

fn show_status(window: &WebviewWindow, text: &str) {
    let _ = window.eval(format!(
        "window.odStatus && window.odStatus({})",
        js_string(text)
    ));
}

fn show_failure(window: &WebviewWindow, text: &str, tail: &str) {
    let _ = window.eval(format!(
        "window.odFailed && window.odFailed({}, {})",
        js_string(text),
        js_string(tail)
    ));
}

#[cfg(windows)]
fn hide_console(command: &mut Command) {
    use std::os::windows::process::CommandExt;
    const CREATE_NO_WINDOW: u32 = 0x0800_0000;
    command.creation_flags(CREATE_NO_WINDOW);
}

#[cfg(not(windows))]
fn hide_console(_command: &mut Command) {}

/// Ends the launcher and everything it started, if asking did not.
fn kill_tree(child: &mut Child) {
    #[cfg(windows)]
    {
        let mut taskkill = Command::new("taskkill");
        taskkill.args(["/T", "/F", "/PID", &child.id().to_string()]);
        hide_console(&mut taskkill);
        let _ = taskkill.status();
    }
    let _ = child.kill();
    let _ = child.wait();
}

fn stop(shared: &Shared) {
    let mut launcher = match shared.lock() {
        Ok(guard) => guard,
        Err(poisoned) => poisoned.into_inner(),
    };
    if let Some(mut stdin) = launcher.stdin.take() {
        let _ = stdin.write_all(b"stop\n");
        let _ = stdin.flush();
    }
    if let Some(mut child) = launcher.child.take() {
        let started = Instant::now();
        loop {
            match child.try_wait() {
                Ok(Some(_)) => return,
                Ok(None) if started.elapsed() < STOP_WAIT => thread::sleep(Duration::from_millis(200)),
                _ => break,
            }
        }
        kill_tree(&mut child);
    }
}

fn start(window: WebviewWindow, root: PathBuf, shared: Shared) {
    // The start page, to come back to if the service stops later.
    let home = window.url().ok();
    let bun = root.join("bin").join(if cfg!(windows) { "bun.exe" } else { "bun" });
    let script = root.join("deploy").join("local").join("start.ts");
    if !bun.exists() || !script.exists() {
        show_failure(
            &window,
            "OpenDuet.exe must stay in the OpenDuet folder, beside bin and deploy. Unzip the whole folder and open OpenDuet.exe from there.",
            &format!("Looked for {}", bun.display()),
        );
        return;
    }
    let data = data_dir(&root);
    let _ = fs::create_dir_all(&data);
    let log_path = data.join("launcher.log");
    let log = Arc::new(Mutex::new(
        OpenOptions::new()
            .create(true)
            .write(true)
            .truncate(true)
            .open(&log_path)
            .ok(),
    ));

    let mut command = Command::new(&bun);
    command
        .arg(&script)
        .current_dir(&root)
        .env("OPENDUET_SHELL", "1")
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped());
    hide_console(&mut command);
    let mut child = match command.spawn() {
        Ok(child) => child,
        Err(error) => {
            show_failure(&window, "The launcher could not be started.", &error.to_string());
            return;
        }
    };
    let stdout = child.stdout.take();
    let stderr = child.stderr.take();
    {
        let mut launcher = shared.lock().unwrap_or_else(|p| p.into_inner());
        launcher.stdin = child.stdin.take();
        launcher.child = Some(child);
    }

    let tail = Arc::new(Mutex::new(Vec::<String>::new()));
    let opened = Arc::new(Mutex::new(false));
    let record = {
        let log = log.clone();
        let tail = tail.clone();
        move |line: &str| {
            if let Ok(mut file) = log.lock() {
                if let Some(file) = file.as_mut() {
                    let _ = writeln!(file, "{line}");
                }
            }
            if let Ok(mut kept) = tail.lock() {
                kept.push(line.to_string());
                let extra = kept.len().saturating_sub(TAIL_LINES);
                kept.drain(..extra);
            }
        }
    };

    if let Some(stderr) = stderr {
        let record = record.clone();
        thread::spawn(move || {
            for line in BufReader::new(stderr).lines().map_while(Result::ok) {
                record(&line);
            }
        });
    }

    let reader = {
        let window = window.clone();
        let opened = opened.clone();
        let record = record.clone();
        thread::spawn(move || {
            if let Some(stdout) = stdout {
                for line in BufReader::new(stdout).lines().map_while(Result::ok) {
                    if let Some(address) = line.strip_prefix("OPENDUET_OPEN ") {
                        // The ticket in the address is not written to the log.
                        record("OPENDUET_OPEN (signed-in address)");
                        if let Ok(url) = Url::parse(address.trim()) {
                            *opened.lock().unwrap_or_else(|p| p.into_inner()) = true;
                            let _ = window.navigate(url);
                        }
                        continue;
                    }
                    record(&line);
                    if let Some(said) = line.strip_prefix("OpenDuet: ") {
                        let mut text = said.to_string();
                        if let Some(first) = text.get(..1) {
                            text = first.to_uppercase() + &text[1..];
                        }
                        show_status(&window, &text);
                    }
                }
            }
        })
    };

    // When the launcher ends on its own, say so in the window.
    thread::spawn(move || {
        let _ = reader.join();
        let ended = shared
            .lock()
            .ok()
            .and_then(|mut launcher| launcher.child.as_mut().map(|child| child.try_wait()));
        // A launcher taken for stopping is the window closing: nothing to show.
        let Some(_) = ended else { return };
        let lines = tail.lock().map(|kept| kept.join("\n")).unwrap_or_default();
        let message = if *opened.lock().unwrap_or_else(|p| p.into_inner()) {
            "OpenDuet stopped. Close this window and open OpenDuet again."
        } else {
            "The lines below say why. Close this window and open OpenDuet again."
        };
        if *opened.lock().unwrap_or_else(|p| p.into_inner()) {
            // Back to the start page so the message has somewhere to go.
            if let Some(url) = home {
                let _ = window.navigate(url);
                thread::sleep(Duration::from_millis(800));
            }
        }
        show_failure(
            &window,
            &format!("{message} The full log is in {}.", log_path.display()),
            &lines,
        );
    });
}

fn main() {
    let root = folder();
    let shared: Shared = Arc::new(Mutex::new(Launcher {
        child: None,
        stdin: None,
    }));

    let run_shared = shared.clone();
    let app = tauri::Builder::default()
        // A second OpenDuet.exe brings this window forward instead of starting again.
        .plugin(tauri_plugin_single_instance::init(|app, _args, _cwd| {
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }
        }))
        .setup(move |app| {
            let data = data_dir(&root);
            let window = WebviewWindowBuilder::new(app, "main", WebviewUrl::App("index.html".into()))
                .title("OpenDuet")
                .inner_size(1280.0, 860.0)
                .min_inner_size(820.0, 560.0)
                .data_directory(data.join("webview"))
                .on_navigation(|url| {
                    if local(url) {
                        return true;
                    }
                    let _ = open::that_detached(url.as_str());
                    false
                })
                // A link that opens a new window: OpenDuet's own pages (a file
                // opened in a new tab) get one, anything else opens in the browser.
                .on_new_window(|url, _features| {
                    if local(&url) {
                        return NewWindowResponse::Allow;
                    }
                    let _ = open::that_detached(url.as_str());
                    NewWindowResponse::Deny
                })
                .build()?;
            let starter = window.clone();
            let shared = shared.clone();
            let root = root.clone();
            thread::spawn(move || start(starter, root, shared));
            Ok(())
        })
        .on_window_event(move |window, event| {
            if let WindowEvent::CloseRequested { api, .. } = event {
                api.prevent_close();
                let _ = window.hide();
                let shared = run_shared.clone();
                let handle = window.app_handle().clone();
                thread::spawn(move || {
                    stop(&shared);
                    handle.exit(0);
                });
            }
        })
        .build(tauri::generate_context!());

    match app {
        Ok(app) => app.run(|_, _| {}),
        Err(error) => {
            eprintln!("OpenDuet could not open its window: {error}");
            std::process::exit(1);
        }
    }
}
