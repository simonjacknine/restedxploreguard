-- SPDX-License-Identifier: GPL-3.0-or-later
local _, NS = ...
local guardedEvents = {"QUEST_DETAIL", "QUEST_PROGRESS", "QUEST_COMPLETE",
    "GOSSIP_SHOW", "QUEST_GREETING", "QUEST_ACCEPT_CONFIRM", "QUEST_AUTOCOMPLETE"}

local function getRestedXP()
    if not LibStub then return end
    local ok, ace = pcall(LibStub, "AceAddon-3.0", true)
    if not ok or not ace or type(ace.GetAddon) ~= "function" then return end
    local found, addon = pcall(ace.GetAddon, ace, "RXPGuides", true)
    if found and type(addon) == "table" then return addon end
end
NS.GetRestedXP = getRestedXP

local function findFrames(callback)
    local result, seen = {}, {}
    local function visit(frame)
        if not frame or seen[frame] then return end
        seen[frame] = true
        if frame.IsForbidden and frame:IsForbidden() then return end
        if frame.IsProtected and frame:IsProtected() then return end
        if frame.GetScript and frame:GetScript("OnEvent") == callback then
            result[#result + 1] = frame
        end
    end
    if GetFramesRegisteredForEvent then
        for _, event in ipairs(guardedEvents) do
            for _, frame in ipairs({GetFramesRegisteredForEvent(event)}) do visit(frame) end
        end
    end
    if #result == 0 and EnumerateFrames then
        local frame = EnumerateFrames()
        while frame do
            visit(frame)
            frame = EnumerateFrames(frame)
        end
    end
    return result
end

function NS.Install()
    if not NS.IsForever() then NS.status = "Only available in WoW Forever"; return false end
    if InCombatLockdown and InCombatLockdown() then
        NS.status = "Integration pending until combat ends"; return false
    end
    local rxp = getRestedXP()
    if not rxp or type(rxp.QuestAutomation) ~= "function" then
        NS.status = "RestedXP is missing or this version is not supported"
        return false
    end
    if NS.wrapper then
        local intact = rxp.QuestAutomation == NS.wrapper
        for _, frame in ipairs(NS.rxpFrames) do
            intact = intact and frame:GetScript("OnEvent") == NS.wrapper
        end
        NS.integrated = intact
        NS.status = intact and "RestedXP protection ready" or "RestedXP integration changed; please /reload"
        return intact
    end
    local original = rxp.QuestAutomation
    local frames = findFrames(original)
    if #frames == 0 then
        NS.status = "RestedXP automation not found; protection is inactive"
        return false
    end
    local function guarded(self, event, ...)
        if NS.ShouldBlock(rxp, event, ...) then
            NS.SelectClassicQuest(rxp, event or NS.VisibleEvent())
            return
        end
        return original(self, event, ...)
    end
    -- RXP stores the original function directly in an anonymous OnEvent frame.
    -- Replacing only rxp.QuestAutomation would leave that path unguarded.
    for _, frame in ipairs(frames) do frame:SetScript("OnEvent", guarded) end
    rxp.QuestAutomation = guarded
    NS.wrapper, NS.rxpFrames = guarded, frames
    NS.integrated, NS.status = true, "RestedXP protection ready"
    return true
end
