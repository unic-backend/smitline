"""Opt-in transport safety for an Android SIM used manually, without a cloud number."""

def android_sim_only(env):
    return str(env.get('SMITLINE_PHONE_TRANSPORT', '')).strip().lower() == 'android-sim'


SIM_ONLY_MESSAGE = 'Android SIM mode: use the native phone app; cloud calls are disabled.'
