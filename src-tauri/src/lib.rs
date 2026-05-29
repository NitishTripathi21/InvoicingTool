use serde_json::Value;
use tauri::Manager;
use tauri_plugin_shell::ShellExt;

#[tauri::command]
async fn python_api(app: tauri::AppHandle, command: String, payload: Value) -> Result<Value, String> {
    let app_data_dir = app.path().app_data_dir().map_err(|err| err.to_string())?;
    std::fs::create_dir_all(&app_data_dir).map_err(|err| err.to_string())?;
    let db_path = app_data_dir.join("invoicing_local.db");

    let output = app
        .shell()
        .sidecar("invoicing-backend")
        .map_err(|err| err.to_string())?
        .args([
            "--db".to_string(),
            db_path.to_string_lossy().to_string(),
            command,
            payload.to_string(),
        ])
        .output()
        .await
        .map_err(|err| format!("Unable to start backend sidecar: {err}"))?;

    if !output.status.success() {
        let stderr = String::from_utf8_lossy(&output.stderr);
        let stdout = String::from_utf8_lossy(&output.stdout);
        return Err(format!("Backend sidecar failed: {stderr}{stdout}"));
    }

    let stdout = String::from_utf8(output.stdout).map_err(|err| err.to_string())?;
    serde_json::from_str(stdout.trim()).map_err(|err| err.to_string())
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .invoke_handler(tauri::generate_handler![python_api])
        .run(tauri::generate_context!())
        .expect("error while running Tauri application");
}
