@{
    GateVersion = '1.0.0'
    # Paths recorded only here (not inherited). Hermes root comes from User ZOLA_HERMES_ROOT at runtime.
    JavaHome    = 'C:\Program Files\Android\Android Studio\jbr'
    AndroidHome = '%LOCALAPPDATA%\Android\Sdk'

    ClearEnvNames = @(
        'PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV', 'HERMES_HOME',
        'PIP_INDEX_URL', 'PIP_EXTRA_INDEX_URL', 'PIP_REQUIRE_VIRTUALENV', 'PIP_TARGET', 'PIP_FIND_LINKS'
    )

    Suites = @(
        @{
            Name             = 'client_checks'
            WorkingDirectory = ''
            Kind             = 'checks'
            TimeoutSec       = 300
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $false
            NeedsAndroid     = $false
            DiscoverS        = ''
            DiscoverT        = ''
            ScriptRelative   = ''
            Command          = @('dotnet', 'run', '--project', 'windows-client\Zola.Client.Checks\Zola.Client.Checks.csproj', '-c', 'Release')
        }
        @{
            Name             = 'stable_scripts'
            WorkingDirectory = ''
            Kind             = 'summary_ps1'
            TimeoutSec       = 720
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $false
            NeedsAndroid     = $false
            DiscoverS        = ''
            DiscoverT        = ''
            ScriptRelative   = 'tools\stable\Test-StableScripts.ps1'
            Command          = @()
        }
        @{
            Name             = 'dev_tools'
            WorkingDirectory = ''
            Kind             = 'summary_ps1'
            TimeoutSec       = 60
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $false
            NeedsAndroid     = $false
            DiscoverS        = ''
            DiscoverT        = ''
            ScriptRelative   = 'tools\dev\Test-DevTools.ps1'
            Command          = @()
        }
        @{
            Name             = 'zola_workspace'
            WorkingDirectory = 'hermes-plugins\zola_workspace'
            Kind             = 'unittest'
            TimeoutSec       = 360
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'tests'
            DiscoverT        = 'tests'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'zola_memory'
            WorkingDirectory = 'hermes-plugins\zola_memory'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'tests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
            UnittestModules  = @(
                'tests.test_episodes_phase4'
                'tests.test_forget_phase4'
                'tests.test_p11_t0_census'
                'tests.test_p11_t0_registry'
                'tests.test_p11_t0_timing'
                'tests.test_p11_t0_vocabulary'
                'tests.test_p11_t1_identity'
                'tests.test_p11_t2_claims'
                'tests.test_p11_t3_b2_hooks'
                'tests.test_p11_t3_origin'
                'tests.test_p11_t4_fingerprints'
                'tests.test_p11_t4_phase4'
                'tests.test_p11_t4_pins'
                'tests.test_p11_t5_forget'
                'tests.test_p11_t5_phase5b'
                'tests.test_p11_t5_pins'
                'tests.test_p11_t7_keyed'
                'tests.test_p11_t7_part2'
                'tests.test_p11_t7_render_lock'
                'tests.test_p11_t7_stop10'
                'tests.test_p11_t7_txnlock'
                'tests.test_p9_store_forget'
                'tests.test_p9_store_origin'
                'tests.test_zola_memory'
            )
        }
        @{
            Name             = 'zola_memory_b'
            WorkingDirectory = 'hermes-plugins\zola_memory'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'tests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
            UnittestModules  = @(
                'tests.test_l6_hold_guard'
                'tests.test_memfile_guard'
                'tests.test_p11_t0_clock'
                'tests.test_p11_t0_races'
                'tests.test_p11_t2_schema'
                'tests.test_p11_t3_extended'
                'tests.test_p11_t3_pins'
                'tests.test_p11_t4_locks'
                'tests.test_p11_t4_remaining'
                'tests.test_p11_t4_writer'
                'tests.test_p11_t5_phase4'
                'tests.test_p11_t5_scopes'
                'tests.test_p11_t7_first_turn'
                'tests.test_p11_t7_gate'
                'tests.test_p11_t7_harness'
                'tests.test_p11_t7_known'
                'tests.test_p11_t7_maintain'
                'tests.test_p11_t7_notebook_keep'
                'tests.test_p11_t7_outside'
                'tests.test_p11_t7_prefix'
                'tests.test_p11_t7_prov'
                'tests.test_p11_t7_retention'
                'tests.test_p11_t7_round'
                'tests.test_p11_t7_savelock'
                'tests.test_p11_t7_stop11'
                'tests.test_p11_t7_stop12'
            )
        }
        @{
            Name             = 'zola_memory_cutover'
            WorkingDirectory = 'hermes-plugins\zola_memory'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'cutovertests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'zola_memory_after'
            WorkingDirectory = 'hermes-plugins\zola_memory'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'aftertests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'zola_memory_slow'
            WorkingDirectory = 'hermes-plugins\zola_memory'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'slowtests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'zola_memory_slow_forget'
            WorkingDirectory = 'hermes-plugins\zola_memory'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'slowforget'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'zola_memory_slow_live'
            WorkingDirectory = 'hermes-plugins\zola_memory'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'slowlive'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'zola_tools'
            WorkingDirectory = 'hermes-plugins\zola_tools'
            Kind             = 'unittest'
            TimeoutSec       = 60
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'tests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        # SP1-T3: zola_tts suite retired — SP-D16, plugin removed; floor 9 → suite retired
        @{
            Name             = 'zola_phone'
            WorkingDirectory = 'hermes-plugins\zola_phone'
            Kind             = 'unittest'
            TimeoutSec       = 120
            NeedsZolaClosed  = $true
            PromoteOnly      = $false
            NeedsPythonPath  = $true
            NeedsAndroid     = $false
            DiscoverS        = 'tests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'speech_owner'
            WorkingDirectory = 'speech-owner'
            Kind             = 'owner_unittest'
            TimeoutSec       = 60
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $false
            NeedsAndroid     = $false
            DiscoverS        = 'tests'
            DiscoverT        = '.'
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'kotlin_unit'
            WorkingDirectory = 'android-companion'
            Kind             = 'kotlin_unit'
            TimeoutSec       = 600
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $false
            NeedsAndroid     = $true
            DiscoverS        = ''
            DiscoverT        = ''
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'assemble_debug'
            WorkingDirectory = 'android-companion'
            Kind             = 'assemble_debug'
            TimeoutSec       = 600
            NeedsZolaClosed  = $false
            PromoteOnly      = $true
            NeedsPythonPath  = $false
            NeedsAndroid     = $true
            DiscoverS        = ''
            DiscoverT        = ''
            ScriptRelative   = ''
            Command          = @()
        }
        @{
            Name             = 'gate_self'
            WorkingDirectory = ''
            Kind             = 'gate_self'
            TimeoutSec       = 120
            NeedsZolaClosed  = $false
            PromoteOnly      = $false
            NeedsPythonPath  = $false
            NeedsAndroid     = $false
            DiscoverS        = ''
            DiscoverT        = ''
            ScriptRelative   = 'tools\test-gate\Test-TestGate.ps1'
            Command          = @()
        }
    )
}
