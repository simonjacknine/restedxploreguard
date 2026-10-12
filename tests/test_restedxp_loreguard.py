"""Behavioral protection tests. WoW APIs are external; addon code uses Lua 5.1."""
from pathlib import Path
import os
import hashlib
import unittest
from lupa.lua51 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "RestedXPLoreGuard"

HARNESS = r'''
NS = {}
frames = {}
messages = {}
SlashCmdList = {}
currentID = 747
C_Texture={GetAtlasInfo=function() return {width=320,height=320} end}
build = 16001
function GetBuildInfo() return '1.60.1', '69893', '', build end
function GetQuestID() return currentID end
function InCombatLockdown() return false end
function CreateFrame(_, name, parent)
    local f = {scripts={}, events={}, shown=false, parent=parent}
    function f:SetScript(k,v) self.scripts[k]=v end
    function f:GetScript(k) return self.scripts[k] end
    function f:HookScript(k,v)
        local old=self.scripts[k]
        self.scripts[k]=function(...) if old then old(...) end; v(...) end
    end
    function f:RegisterEvent(e) self.events[e]=true end
    function f:IsProtected() return false end
    function f:Show() self.shown=true end
    function f:Hide() self.shown=false end
    function f:IsShown() return self.shown end
    function f:IsVisible() return self.shown and (not self.parent or self.parent:IsVisible()) end
    function f:SetPoint(...) self.point={...} end
    function f:SetSize(...) end
    function f:SetFrameStrata(...) end
    function f:EnableMouse(...) end
    function f:SetFrameLevel(v) self.level=v end
    function f:GetFrameLevel() return self.level or 1 end
    function f:CreateFontString()
        local t={SetPoint=function() end,SetTextColor=function() end,
                 Show=function(self) self.shown=true end,Hide=function(self) self.shown=false end}
        function t:SetText(v) self.text=v end
        self.label=t; return t
    end
    function f:CreateTexture()
        local t={SetAllPoints=function() end,SetColorTexture=function() end,
                 Hide=function(self) self.shown=false end,Show=function(self) self.shown=true end}
        function t:SetAtlas(name) self.atlas=name end
        return t
    end
    frames[#frames+1]=f
    if name then _G[name]=f end
    return f
end
function GetFramesRegisteredForEvent(e)
    local found={}
    for _,f in ipairs(frames) do if f.events[e] then found[#found+1]=f end end
    return unpack(found)
end
UIParent=CreateFrame('Frame')
UIParent:Show()
QuestFrame=CreateFrame('Frame')
QuestFrameDetailPanel=CreateFrame('Frame')
QuestFrameProgressPanel=CreateFrame('Frame')
QuestFrameRewardPanel=CreateFrame('Frame')
QuestFrameGreetingPanel=CreateFrame('Frame')
GossipFrame=CreateFrame('Frame')
DEFAULT_CHAT_FRAME={AddMessage=function(_,v) messages[#messages+1]=v end}
C_GossipInfo={GetAvailableQuests=function() return available or {} end,
              GetActiveQuests=function() return active or {} end}
selected=0
local function selectQuest(kind,value)
    selected=selected+1; selectedKind=kind; selectedValue=value
end
C_GossipInfo.SelectActiveQuest=function(id) selectQuest('active',id) end
C_GossipInfo.SelectAvailableQuest=function(id) selectQuest('available',id) end
function GetNumActiveQuests() return #(active or {}) end
function GetNumAvailableQuests() return #(available or {}) end
function GetActiveTitle(i) local q=active[i]; return q.title,q.isComplete end
function GetActiveQuestID(i) return active[i].questID end
function GetAvailableQuestInfo(i) return false,0,false,false,available[i].questID end
function SelectActiveQuest(i) selectQuest('active-index',i) end
function SelectAvailableQuest(i) selectQuest('available-index',i) end
function IsControlKeyDown() return controlDown==true end
RXP={questAccept={},questTurnIn={},disabledQuests={},
 settings={profile={enableQuestAutomation=true}}}
calls=0
function RXP:QuestAutomation(event,...) calls=calls+1; return 'forwarded',event end
rxpFrame=CreateFrame('Frame')
rxpFrame:RegisterEvent('QUEST_DETAIL')
rxpFrame:SetScript('OnEvent',RXP.QuestAutomation)
LibStub=function() return {GetAddon=function() return RXP end} end
C_Timer={After=function(_,f) f() end}
function fire(event,...)
    local dispatch={}
    for _,f in ipairs(frames) do
        if f.events[event] and f.scripts.OnEvent then dispatch[#dispatch+1]=f end
    end
    for _,f in ipairs(dispatch) do f.scripts.OnEvent(f,event,...) end
end
function loadAddonFile(code) assert(loadstring(code))('RestedXPLoreGuard',NS) end
'''


class LoreGuardTests(unittest.TestCase):
    def setUp(self):
        self.boot()

    def boot(self, prelude=""):
        self.assertTrue((ADDON / "Core.lua").is_file(), "LoreGuard implementation missing")
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(HARNESS)
        self.lua.execute(prelude)
        if hasattr(self, "prepare_upstream"):
            self.prepare_upstream()
        for name in ("VanillaQuests.lua", "Core.lua", "Integration.lua", "Main.lua"):
            self.lua.globals().loadAddonFile((ADDON / name).read_text(encoding="utf-8-sig"))
        indicator = ADDON / "StepIndicator.lua"
        if indicator.exists():
            self.lua.globals().loadAddonFile(indicator.read_text(encoding="utf-8-sig"))
        self.lua.execute("fire('ADDON_LOADED','RestedXPLoreGuard'); fire('PLAYER_LOGIN')")

    def test_classic_range_boundaries_and_gaps(self):
        self.lua.execute('''
            assert(NS.Classify(747)=='classic')
            assert(NS.Classify(2)=='classic' and NS.Classify(5)=='classic')
            assert(NS.Classify(40)=='classic' and NS.Classify(41)=='forever')
            assert(NS.Classify(9665)=='classic' and NS.Classify(9666)=='forever')
            assert(NS.Classify(900001)=='forever')
            for _,id in ipairs({0,-1,1.5,'747',false}) do
                assert(NS.Classify(id)=='unknown')
            end
            assert(NS.Classify(nil)=='unknown')
        ''')

    def test_event_frame_and_direct_calls_block_new_allow_classic(self):
        self.lua.execute('''
            assert(NS.integrated)
            for _,event in ipairs({'QUEST_DETAIL','QUEST_PROGRESS','QUEST_COMPLETE'}) do
                currentID=900001
                rxpFrame:GetScript('OnEvent')(rxpFrame,event)
                RXP:QuestAutomation(event)
                assert(calls==0)
                currentID=747
                local result,e=RXP:QuestAutomation(event)
                assert(result=='forwarded' and e==event)
                calls=0
            end
        ''')

    def test_unknown_current_id_fails_closed_without_new_label(self):
        self.lua.execute('''
            currentID=0; RXP:QuestAutomation('QUEST_DETAIL')
            assert(calls==0)
            fire('QUEST_DETAIL')
            assert(not RestedXPLoreGuardNotice:IsShown())
        ''')

    def test_mixed_npc_lists_without_eligible_classic_quests_stay_manual(self):
        self.lua.execute('''
            available={{questID=747},{questID=900001}}
            RXP:QuestAutomation('GOSSIP_SHOW'); assert(calls==0)
            available={{questID=747}}; active={{questID=900001,isComplete=true}}
            RXP:QuestAutomation('GOSSIP_SHOW'); assert(calls==0)
            active={}; RXP:QuestAutomation('GOSSIP_SHOW'); assert(calls==1)
        ''')

    def test_legacy_greeting_turns_in_cliffspring_river_among_other_offers(self):
        self.lua.execute('''
            assert(NS.Classify(4762)=='classic')
            active={{questID=4762,title='The Cliffspring River',isComplete=true}}
            available={{questID=953},{questID=900001}}
            RXP.GetStepQuestReward=function(id) return 0,id==4762 end
            RXP:QuestAutomation('QUEST_GREETING')
            assert(selected==1 and selectedKind=='active-index' and selectedValue==1)
            assert(calls==0)
            QuestFrameGreetingPanel:Show()
            RXP.QuestAutomation()
            assert(selected==2)
            currentID=4762
            RXP:QuestAutomation('QUEST_PROGRESS'); RXP:QuestAutomation('QUEST_COMPLETE')
            assert(calls==2)
        ''')

    def test_legacy_greeting_uses_ids_not_colliding_titles(self):
        self.lua.execute('''
            active={{questID=900001,title='The Cliffspring River',isComplete=true},
                    {questID=4762,title='The Cliffspring River',isComplete=true}}
            RXP.GetStepQuestReward=function() return 0,true end
            RXP:QuestAutomation('QUEST_GREETING')
            assert(selected==1 and selectedValue==2)
            active={}
            available={{questID=900001},{questID=747}}
            RXP.QuestAutoAccept=function() return true end
            RXP:QuestAutomation('QUEST_GREETING')
            assert(selected==2 and selectedKind=='available-index' and selectedValue==2)
            currentID=900001; RXP:QuestAutomation('QUEST_DETAIL'); assert(calls==0)
        ''')

    def test_mixed_gossip_selects_only_eligible_classic_quests(self):
        self.lua.execute('''
            active={{questID=900001,isComplete=true},{questID=4762,isComplete=true}}
            available={{questID=900002},{questID=747}}
            RXP.GetStepQuestReward=function() return 0,true end
            RXP.QuestAutoAccept=function() return true end
            RXP:QuestAutomation('GOSSIP_SHOW')
            assert(selected==1 and selectedKind=='active' and selectedValue==4762)
            active={}
            RXP:QuestAutomation('GOSSIP_SHOW')
            assert(selected==2 and selectedKind=='available' and selectedValue==747)
            assert(calls==0)
        ''')

    def test_selective_automation_respects_rxp_controls_and_quest_eligibility(self):
        self.lua.execute('''
            active={{questID=747,isComplete=true}}
            available={{questID=900001},{questID=2}}
            RXP.GetStepQuestReward=function() return 0,false end
            RXP.QuestAutoAccept=function() return false end
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==0)
            RXP.GetStepQuestReward=function() return 0,true end
            RXP.QuestAutoAccept=function() return true end
            RXP.settings.profile.enableQuestAutomation=false
            RXP:QuestAutomation('QUEST_GREETING'); RXP:QuestAutomation('GOSSIP_SHOW')
            assert(selected==0)
            RXP.settings.profile.enableQuestAutomation=true; controlDown=true
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==0)
            controlDown=false; RXP.isHidden=true
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==0)
            RXP.isHidden=false; active[1].isComplete=false
            RXP:QuestAutomation('QUEST_GREETING')
            assert(selected==1 and selectedKind=='available-index' and selectedValue==2)
        ''')

    def test_missing_ids_or_legacy_id_apis_never_use_stale_current_id(self):
        self.lua.execute('''
            active={{title='The Hunt Begins',isComplete=true}}
            available={{title='The Hunt Begins'}}
            currentID=747
            RXP.GetStepQuestReward=function() return 0,true end
            RXP.QuestAutoAccept=function() return true end
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==0)
            GetActiveQuestID=nil; GetAvailableQuestInfo=nil
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==0)
        ''')

    def test_selection_honors_explicit_quest_overrides(self):
        self.lua.execute('''
            available={{questID=900001},{questID=747}}
            RXP.QuestAutoAccept=function() return true end
            SlashCmdList.RESTEDXPLOREGUARD('protect 747')
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==0)
            SlashCmdList.RESTEDXPLOREGUARD('allow 900001')
            RXP:QuestAutomation('QUEST_GREETING')
            assert(selected==1 and selectedValue==1)
        ''')

    def test_missing_selection_api_cannot_use_available_selector_for_turnin(self):
        self.lua.execute('''
            active={{questID=747,isComplete=true}}
            available={{questID=900001}}
            RXP.GetStepQuestReward=function() return 0,true end
            C_GossipInfo.SelectActiveQuest=nil
            RXP:QuestAutomation('GOSSIP_SHOW'); assert(selected==0)
            SelectActiveQuest=nil
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==0)
        ''')

    def test_unknown_gossip_and_legacy_greeting_preserve_manual_choice(self):
        self.lua.execute('''
            available={{title='No ID'}}
            RXP:QuestAutomation('GOSSIP_SHOW'); assert(calls==0)
            C_GossipInfo=nil
            RXP:QuestAutomation('GOSSIP_SHOW'); assert(calls==0)
            RXP:QuestAutomation('QUEST_GREETING'); assert(calls==0)
        ''')

    def test_eventless_retry_uses_visible_panel_not_stale_id(self):
        self.lua.execute('''
            currentID=900001; QuestFrameDetailPanel:Show()
            RXP:QuestAutomation(); assert(calls==0)
            currentID=747; RXP:QuestAutomation(); assert(calls==1)
            available={{questID=900001}}; GossipFrame:Show()
            RXP:QuestAutomation(); assert(calls==1)
        ''')

    def test_shared_quest_uses_payload_id_and_never_trusts_legacy_title(self):
        self.lua.execute('''
            currentID=747
            RXP:QuestAutomation('QUEST_ACCEPT_CONFIRM','Player','New',900001)
            assert(calls==0)
            RXP.questAccept.Classic={questId=747}
            RXP:QuestAutomation('QUEST_ACCEPT_CONFIRM','Player','Classic')
            assert(calls==0)
            RXP:QuestAutomation('QUEST_ACCEPT_CONFIRM','Player','Unknown')
            assert(calls==0)
            RXP:QuestAutomation('QUEST_ACCEPT_CONFIRM','Player','Classic',747)
            assert(calls==1)
        ''')

    def test_autocomplete_and_non_action_events(self):
        self.lua.execute('''
            RXP:QuestAutomation('QUEST_AUTOCOMPLETE',900001); assert(calls==0)
            RXP:QuestAutomation('QUEST_AUTOCOMPLETE',747); assert(calls==1)
            RXP:QuestAutomation('QUEST_ACCEPTED',900001)
            RXP:QuestAutomation('QUEST_TURNED_IN',900001)
            assert(calls==3)
        ''')

    def test_overrides_and_disable_take_effect_without_changing_rxp(self):
        self.lua.execute('''
            local profile=RXP.settings.profile
            SlashCmdList.RESTEDXPLOREGUARD('allow 900001')
            assert(NS.Classify(900001)=='classic')
            SlashCmdList.RESTEDXPLOREGUARD('protect 747')
            assert(NS.Classify(747)=='forever')
            SlashCmdList.RESTEDXPLOREGUARD('reset 747')
            assert(NS.Classify(747)=='classic')
            SlashCmdList.RESTEDXPLOREGUARD('off')
            currentID=900002; RXP:QuestAutomation('QUEST_COMPLETE'); assert(calls==1)
            SlashCmdList.RESTEDXPLOREGUARD('on')
            RXP:QuestAutomation('QUEST_COMPLETE'); assert(calls==1)
            assert(RXP.settings.profile==profile and profile.enableQuestAutomation==true)
        ''')

    def test_quest_logo_with_deduplicated_chat_and_cleanup(self):
        self.lua.execute('''
            currentID=900001; QuestFrame:Show()
            local before=#messages
            fire('QUEST_DETAIL'); fire('QUEST_DETAIL')
            assert(RestedXPLoreGuardNotice:IsShown())
            assert(RestedXPLoreGuardNotice.icon.atlas=='logo-wow-forever')
            assert(RestedXPLoreGuardNotice.label==nil)
            assert(RestedXPLoreGuardNotice.parent==QuestFrame)
            assert(#messages==before+1)
            fire('QUEST_FINISHED'); assert(not RestedXPLoreGuardNotice:IsShown())
            fire('QUEST_COMPLETE'); assert(#messages==before+2)
            SlashCmdList.RESTEDXPLOREGUARD('off')
            assert(not RestedXPLoreGuardNotice:IsShown())
        ''')

    def test_install_idempotent_and_unrelated_frame_untouched(self):
        self.lua.execute('''
            local foreign=CreateFrame('Frame'); foreign:RegisterEvent('QUEST_DETAIL')
            local f=function() end; foreign:SetScript('OnEvent',f)
            NS.Install(); NS.Install()
            assert(foreign:GetScript('OnEvent')==f)
            currentID=747; fire('QUEST_DETAIL'); assert(calls==1)
        ''')

    def test_manual_blizzard_actions_remain_callable(self):
        self.lua.execute('''
            accepted=0; rewarded=0
            AcceptQuest=function() accepted=accepted+1 end
            GetQuestReward=function() rewarded=rewarded+1 end
            local a,r=AcceptQuest,GetQuestReward
            currentID=900001; NS.Install(); RXP:QuestAutomation('QUEST_DETAIL')
            assert(AcceptQuest==a and GetQuestReward==r)
            AcceptQuest(); GetQuestReward(1)
            assert(accepted==1 and rewarded==1)
        ''')

    def test_other_client_does_not_modify_restedxp(self):
        self.boot("build=11509")
        self.lua.execute('''
            assert(not NS.integrated)
            currentID=900001; RXP:QuestAutomation('QUEST_DETAIL'); assert(calls==1)
            fire('QUEST_DETAIL'); assert(not RestedXPLoreGuardNotice:IsShown())
        ''')

    def test_missing_dependency_reports_no_protection_and_can_retry(self):
        self.boot("savedLib=LibStub; LibStub=nil")
        self.lua.execute('''
            fire('PLAYER_ENTERING_WORLD'); assert(not NS.integrated)
            assert(messages[#messages]:find('RestedXP is missing',1,true))
            LibStub=savedLib; SlashCmdList.RESTEDXPLOREGUARD('status')
            assert(NS.integrated)
            currentID=900001; RXP:QuestAutomation('QUEST_COMPLETE'); assert(calls==0)
        ''')

    def test_corrupt_saved_variables_are_repaired_and_off_is_preserved(self):
        self.boot("RestedXPLoreGuardDB={enabled=false,overrides='bad'}")
        self.lua.execute('''
            assert(type(NS.db.overrides)=='table')
            currentID=900001; RXP:QuestAutomation('QUEST_DETAIL'); assert(calls==1)
        ''')
        self.boot("RestedXPLoreGuardDB='bad'")
        self.lua.execute("assert(NS.db.enabled and type(NS.db.overrides)=='table')")

    def test_frame_enumeration_fallback_finds_anonymous_callback(self):
        self.boot('''
            GetFramesRegisteredForEvent=nil
            function EnumerateFrames(previous)
                if not previous then return frames[1] end
                for i,f in ipairs(frames) do if f==previous then return frames[i+1] end end
            end
        ''')
        self.lua.execute('''
            assert(NS.integrated)
            currentID=900001; fire('QUEST_DETAIL'); assert(calls==0)
        ''')

    def test_unavailable_frame_discovery_does_not_claim_protection(self):
        self.boot("GetFramesRegisteredForEvent=nil")
        self.lua.execute('''
            assert(not NS.integrated)
            fire('PLAYER_ENTERING_WORLD')
            assert(messages[#messages]:find('protection is inactive',1,true))
        ''')

    def test_replaced_handler_is_reported_as_lost_integration(self):
        self.lua.execute('''
            rxpFrame:SetScript('OnEvent',function() end)
            SlashCmdList.RESTEDXPLOREGUARD('status')
            assert(not NS.integrated)
            assert(messages[#messages]:find('integration changed',1,true))
        ''')

    def test_baseline_ranges_are_sorted_and_nonoverlapping(self):
        self.lua.execute('''
            local last=0
            for _,range in ipairs(NS.VanillaQuestRanges) do
                assert(range[1]>last and range[2]>=range[1]); last=range[2]
            end
        ''')

    def test_enabling_or_protecting_open_quest_updates_notice_immediately(self):
        self.lua.execute('''
            currentID=747; QuestFrame:Show(); QuestFrameDetailPanel:Show()
            SlashCmdList.RESTEDXPLOREGUARD('protect 747')
            assert(RestedXPLoreGuardNotice:IsShown())
            SlashCmdList.RESTEDXPLOREGUARD('off')
            assert(not RestedXPLoreGuardNotice:IsShown())
            SlashCmdList.RESTEDXPLOREGUARD('on')
            assert(RestedXPLoreGuardNotice:IsShown())
        ''')


class StepIndicatorTests(unittest.TestCase):
    boot = LoreGuardTests.boot

    def setUp(self):
        self.boot()
        self.assertTrue(self.lua.eval("type(NS.UpdateStepIndicators)=='function'"),
                        "Step indicator feature missing")
        self.lua.execute('''
            C_Texture={GetAtlasInfo=function(name)
                if name=='logo-wow-forever' then return {width=320,height=320} end
            end}
            GameTooltip={shown=false,
                SetOwner=function(self,owner) self.owner=owner end,
                SetText=function(self,text) self.text=text end,
                AddLine=function() end,
                Show=function(self) self.shown=true end,
                Hide=function(self) self.shown=false end,
                IsOwned=function(self,owner) return self.owner==owner end}
            RXP.RXPFrame=CreateFrame('Frame',nil,UIParent); RXP.RXPFrame:Show()
            local holder=CreateFrame('Frame',nil,RXP.RXPFrame); holder:Show()
            RXP.RXPFrame.CurrentStepFrame=holder
            newStep={active=true,index=94,elements={{questId=900001,tag='turnin',text='Turn in New'}}}
            oldStep={active=true,index=95,elements={{questId=747,tag='accept',text='Accept Classic'}}}
            RXP.RXPFrame.activeSteps={newStep,oldStep}
            newFrame=CreateFrame('Frame',nil,holder); newFrame.step=newStep; newFrame:Show()
            oldFrame=CreateFrame('Frame',nil,holder); oldFrame.step=oldStep; oldFrame:Show()
            holder.framePool={newFrame,oldFrame}
        ''')

    def test_new_step_has_attached_logo_without_quest_dialog(self):
        self.lua.execute('''
            assert(not QuestFrame:IsShown())
            NS.UpdateStepIndicators()
            local badge=NS.stepIndicators[newFrame]
            assert(badge and badge:IsVisible())
            assert(badge.parent==newFrame and badge.point[2]==newFrame)
            assert(badge.icon.atlas=='logo-wow-forever')
            assert(not NS.stepIndicators[oldFrame])
            badge:GetScript('OnEnter')(badge)
            assert(GameTooltip.shown and GameTooltip.text=='New Forever Quest')
            badge:GetScript('OnLeave')(badge); assert(not GameTooltip.shown)
        ''')

    def test_timer_updates_recycled_steps_without_quest_events(self):
        self.lua.execute('''
            local update,owner
            for _,frame in ipairs(frames) do
                if frame:GetScript('OnUpdate') then update=frame:GetScript('OnUpdate'); owner=frame end
            end
            assert(update)
            update(owner,0.19); assert(not NS.stepIndicators[newFrame])
            update(owner,0.02); assert(NS.stepIndicators[newFrame]:IsShown())
            newFrame.step=oldStep
            update(owner,0.21); assert(not NS.stepIndicators[newFrame]:IsShown())
        ''')

    def test_completed_skipped_and_hidden_steps_remove_marker(self):
        self.lua.execute('''
            NS.UpdateStepIndicators(); local badge=NS.stepIndicators[newFrame]
            newStep.elements[1].completed=true; NS.UpdateStepIndicators(); assert(not badge:IsShown())
            newStep.elements[1].completed=nil; newStep.elements[1].skip=true
            NS.UpdateStepIndicators(); assert(not badge:IsShown())
            newStep.elements[1].skip=nil; newStep.hidewindow=true
            NS.UpdateStepIndicators(); assert(not badge:IsShown())
        ''')

    def test_frame_reuse_and_inactive_sticky_steps_do_not_leave_stale_icons(self):
        self.lua.execute('''
            NS.UpdateStepIndicators(); local badge=NS.stepIndicators[newFrame]
            newFrame.step=oldStep; NS.UpdateStepIndicators(); assert(not badge:IsShown())
            newFrame.step=newStep; newStep.active=false
            NS.UpdateStepIndicators(); assert(not badge:IsShown())
            newStep.active=true; NS.UpdateStepIndicators(); assert(badge:IsShown())
            RXP.RXPFrame.CurrentStepFrame.framePool={oldFrame}
            NS.UpdateStepIndicators(); assert(not badge:IsShown())
        ''')

    def test_parent_hide_disable_and_override_clear_badge_and_tooltip(self):
        self.lua.execute('''
            NS.UpdateStepIndicators(); local badge=NS.stepIndicators[newFrame]
            badge:GetScript('OnEnter')(badge)
            newFrame:Hide(); NS.UpdateStepIndicators()
            assert(not badge:IsShown() and not GameTooltip.shown)
            newFrame:Show(); NS.UpdateStepIndicators()
            SlashCmdList.RESTEDXPLOREGUARD('off'); NS.UpdateStepIndicators()
            assert(not badge:IsShown())
            SlashCmdList.RESTEDXPLOREGUARD('on'); NS.UpdateStepIndicators()
            assert(badge:IsShown())
            SlashCmdList.RESTEDXPLOREGUARD('allow 900001'); NS.UpdateStepIndicators()
            assert(not badge:IsShown())
        ''')

    def test_unknown_and_hidden_condition_ids_do_not_mark_a_step(self):
        self.lua.execute('''
            newStep.elements={{questId=900001,tag='isOnQuest'},
                {questId=0,tag='accept',text='Loading'}}
            NS.UpdateStepIndicators(); assert(not NS.stepIndicators[newFrame])
        ''')

    def test_missing_atlas_uses_forever_fallback_without_lua_error(self):
        self.lua.execute('''
            C_Texture=nil
            NS.UpdateStepIndicators(); local badge=NS.stepIndicators[newFrame]
            assert(badge:IsShown() and badge.fallback.shown)
        ''')

    def test_v2_uses_only_own_visible_items_not_party_steps(self):
        self.lua.execute('''
            RXP.RXPFrame.CurrentStepFrame:Hide()
            RXP.player={name='Me'}
            local modern=CreateFrame('Frame',nil,UIParent); modern:Show()
            RXP.v2={state={player={Me={activeStepItems={{frame=modern,rxpRenderIndex=94}}},
                Friend={activeStepItems={{frame=oldFrame,rxpRenderIndex=94}}}}}}
            NS.UpdateStepIndicators()
            assert(NS.stepIndicators[modern]:IsShown())
            assert(not NS.stepIndicators[oldFrame])
        ''')


class UpstreamIntegrationTests(unittest.TestCase):
    """Executes pinned real RXP methods; no RXP implementation is bundled."""
    boot = LoreGuardTests.boot

    def setUp(self):
        source_path = os.environ.get("RESTEDXP_REFERENCE")
        if not source_path:
            self.skipTest("Set RESTEDXP_REFERENCE to pinned RXPGuides.lua (see README)")
        raw = Path(source_path).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "4be29dc6c5b7a529351606bf1974cd568653ed3cf365f67f6a46f6822cdff6ca")
        self.source = raw.decode("utf-8")
        self.boot()

    def prepare_upstream(self):
        chunks = []
        for start, end in (
            ("function addon.QuestAutoAccept", "function addon.IsPlayerSpell"),
            ("local function handleQuestComplete()", "-- Not hooked by createLogRewardChoiceIcons"),
            ("local turnInTimer = 0", "function addon.IsNewCharacter()"),
        ):
            chunks.append(self.source[self.source.index(start):self.source.index(end)])
        self.lua.execute(r'''
            accepted,completed,rewarded,confirmed,selected,hidden=0,0,0,0,0,0
            function AcceptQuest() accepted=accepted+1 end
            function CompleteQuest() completed=completed+1 end
            function GetQuestReward() rewarded=rewarded+1 end
            function ConfirmAcceptQuest() confirmed=confirmed+1 end
            function HideUIPanel() hidden=hidden+1 end
            function GetNumQuestChoices() return choices or 0 end
            function IsQuestCompletable() return true end
            function IsControlKeyDown() return false end
            function GetTime() return 100 end
            function GossipGetNumActiveQuests() return #(active or {}) end
            function GossipGetNumAvailableQuests() return #(available or {}) end
            function GossipGetNumOptions() return 0 end
            function GossipSelectActiveQuest() selected=selected+1 end
            function GossipSelectAvailableQuest() selected=selected+1 end
            RXP.SendEvent=function() end
            RXP.settings.profile.enableQuestRewardAutomation=true
            for _,id in ipairs({747,900001}) do
                RXP.questAccept[id]={questId=id,step={active=true}}
                RXP.questTurnIn[id]={questId=id,reward=2}
            end
        ''')
        self.lua.execute("local addon=RXP\n" + "\n".join(chunks))
        self.lua.execute('''
            originalAutomation=RXP.QuestAutomation
            rxpFrame:SetScript('OnEvent',originalAutomation)
        ''')

    def test_original_would_accept_new_quest_guard_blocks_both_paths(self):
        self.lua.execute('''
            currentID=900001
            originalAutomation(rxpFrame,'QUEST_DETAIL'); assert(accepted==1)
            accepted=0; hidden=0
            rxpFrame:GetScript('OnEvent')(rxpFrame,'QUEST_DETAIL')
            RXP.QuestAutomation(nil,'QUEST_DETAIL')
            assert(accepted==0 and hidden==0)
            currentID=747; RXP:QuestAutomation('QUEST_DETAIL'); assert(accepted==1)
        ''')

    def test_new_progress_and_every_reward_count_require_manual_action(self):
        self.lua.execute('''
            currentID=900001
            originalAutomation(rxpFrame,'QUEST_PROGRESS'); assert(completed==1)
            completed=0
            RXP:QuestAutomation('QUEST_PROGRESS'); assert(completed==0)
            for _,n in ipairs({0,1,3}) do
                choices=n
                originalAutomation(rxpFrame,'QUEST_COMPLETE'); assert(rewarded==1)
                rewarded=0
                RXP:QuestAutomation('QUEST_COMPLETE'); assert(rewarded==0)
            end
            currentID=747; choices=0
            RXP:QuestAutomation('QUEST_PROGRESS'); assert(completed==1)
            RXP:QuestAutomation('QUEST_COMPLETE'); assert(rewarded==1)
        ''')

    def test_real_gossip_selection_and_eventless_poll_obey_guard(self):
        self.lua.execute('''
            available={{questID=900001},{questID=747}}
            originalAutomation(rxpFrame,'GOSSIP_SHOW'); assert(selected==1)
            selected=0; GossipFrame:Show()
            RXP.QuestAutomation()
            assert(selected==1 and selectedValue==747)
            available={{questID=747}}
            RXP.QuestAutomation(); assert(selected==2)
        ''')

    def test_real_legacy_greeting_then_classic_progress_and_reward(self):
        self.lua.execute('''
            active={{questID=747,title='The Hunt Begins',isComplete=true},
                    {questID=900001,title='New Forever Quest',isComplete=true}}
            available={{questID=900002}}
            RXP.questTurnIn['The Hunt Begins']=RXP.questTurnIn[747]
            RXP:QuestAutomation('QUEST_GREETING')
            assert(selected==1 and selectedValue==1)
            currentID=747; choices=0
            RXP:QuestAutomation('QUEST_PROGRESS')
            RXP:QuestAutomation('QUEST_COMPLETE')
            assert(completed==1 and rewarded==1)
            active={{questID=900001,title='New Forever Quest',isComplete=true}}
            RXP:QuestAutomation('QUEST_GREETING'); assert(selected==1)
            currentID=900001
            RXP:QuestAutomation('QUEST_PROGRESS'); RXP:QuestAutomation('QUEST_COMPLETE')
            assert(completed==1 and rewarded==1)
        ''')

    def test_recent_classic_turnin_cannot_close_new_lore_window(self):
        self.lua.execute('''
            RXP:QuestAutomation('QUEST_TURNED_IN',747)
            currentID=900002
            originalAutomation(rxpFrame,'QUEST_DETAIL'); assert(hidden==1)
            hidden=0
            RXP:QuestAutomation('QUEST_TURNED_IN',747)
            RXP:QuestAutomation('QUEST_DETAIL'); assert(hidden==0)
        ''')

    def test_legacy_shared_new_quest_with_classic_title_is_not_confirmed(self):
        self.lua.execute('''
            RXP.questAccept['Shared title']={questId=747,step={active=true}}
            currentID=900001
            originalAutomation(rxpFrame,'QUEST_ACCEPT_CONFIRM','Player','Shared title')
            assert(confirmed==1); confirmed=0
            RXP:QuestAutomation('QUEST_ACCEPT_CONFIRM','Player','Shared title')
            assert(confirmed==0)
        ''')


if __name__ == '__main__':
    unittest.main()
