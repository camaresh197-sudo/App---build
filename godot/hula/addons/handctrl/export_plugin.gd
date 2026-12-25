@tool
extends EditorPlugin

var _exp: HandCtrlExportPlugin

func _enter_tree() -> void:
	_exp = HandCtrlExportPlugin.new()
	add_export_plugin(_exp)

func _exit_tree() -> void:
	if _exp != null:
		remove_export_plugin(_exp)
		_exp = null

class HandCtrlExportPlugin extends EditorExportPlugin:
	const PLUGIN_NAME := "HandCtrl"

	func _get_name() -> String:
		return PLUGIN_NAME

	func _supports_platform(platform: EditorExportPlatform) -> bool:
		return platform is EditorExportPlatformAndroid

	func _get_android_libraries(platform: EditorExportPlatform, debug: bool) -> PackedStringArray:
		var rel := "res://addons/handctrl/bin/handctrl-release.aar"
		if debug and FileAccess.file_exists("res://addons/handctrl/bin/handctrl-debug.aar"):
			rel = "res://addons/handctrl/bin/handctrl-debug.aar"
		if FileAccess.file_exists(rel):
			return PackedStringArray([rel])
		return PackedStringArray()

	func _get_android_dependencies(_platform: EditorExportPlatform, _debug: bool) -> PackedStringArray:
		return PackedStringArray([
			"androidx.core:core-ktx:1.13.1",
			"androidx.camera:camera-core:1.4.1",
			"androidx.camera:camera-camera2:1.4.1",
			"androidx.camera:camera-lifecycle:1.4.1",
			"com.google.mediapipe:tasks-vision:0.10.20",
		])

	func _get_android_manifest_application_element_contents(_platform: EditorExportPlatform, _debug: bool) -> String:
		return '<meta-data android:name="org.godotengine.plugin.v2.HandCtrl" android:value="com.camaresh.handctrl.HandCtrlPlugin" />'
