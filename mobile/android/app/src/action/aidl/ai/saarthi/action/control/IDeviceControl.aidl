// Adapted from freefall (MIT), Copyright (c) 2026 Ivan Malison
// https://github.com/colonelpanic8/freefall : android/.../control/IDeviceControl.aidl
// Trimmed for Saarthi: input primitives only (no screen capture, no virtual display).
package ai.saarthi.action.control;

/**
 * Fixed input primitives executed by a Shizuku user service running as shell (UID 2000).
 * Never accepts arbitrary shell commands.
 */
interface IDeviceControl {
    void destroy() = 16777114;
    /** One primitive command; returns {"ok":..., "detail":..., "dispatched":..., "recoverable":...}. */
    String command(String method, String params, long timeoutMillis) = 1;
}
