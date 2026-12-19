use framework "Foundation"
use scripting additions

on asJSON(payload)
    set jsonData to current application's NSJSONSerialization's dataWithJSONObject:payload options:8 |error|:(missing value)
    return (current application's NSString's alloc()'s initWithData:jsonData encoding:4) as text
end asJSON

on sameText(firstValue, secondValue)
    set sourceString to current application's NSString's stringWithString:(firstValue as text)
    return (sourceString's isEqualToString:(secondValue as text)) as boolean
end sameText

on rangeText(spanRef)
    tell application "Microsoft Word" to set spanValue to content of spanRef
    if spanValue is missing value then return ""
    return spanValue
end rangeText

on localPath(manuscript)
    tell application "Microsoft Word" to set fileName to full name of manuscript as text
    if fileName starts with "/" then return fileName
    if fileName does not contain ":" or fileName contains "://" then return fileName
    return POSIX path of fileName
end localPath

on checkTarget(manuscript, expectedPath)
    if expectedPath does not start with "/" or not my sameText(my localPath(manuscript), expectedPath) then error "Active document changed or path is not local. Check status."
    tell application "Microsoft Word"
        if not my sameText(my localPath(active document), expectedPath) then error "Window changed."
        if read only of manuscript then error "Read-only document."
    end tell
end checkTarget

on documentInfo(manuscript)
    tell application "Microsoft Word"
        return {|path|:my localPath(manuscript), |saved|:(get saved of manuscript), |tracking|:(get track revisions of manuscript), |readOnly|:(get read only of manuscript), |comments|:(count Word comments of manuscript), |revisions|:(count revisions of manuscript), |paragraphs|:(count paragraphs of manuscript)}
    end tell
end documentInfo

on describeRange(spanRef)
    tell application "Microsoft Word"
        return {|start|:(get start of content of spanRef), |end|:(get end of content of spanRef), |text|:my rangeText(spanRef), |main|:(story type of spanRef is main text story), |fields|:(count fields of spanRef), |math|:(count math objects of spanRef), |images|:(count inline shapes of spanRef)}
    end tell
end describeRange

on readNote(manuscript, noteNumber)
    tell application "Microsoft Word"
        if noteNumber < 1 or noteNumber > (count Word comments of manuscript) then error "Comment index changed."
        set feedback to Word comment noteNumber of manuscript
        set noteScope to scope of feedback
        return {|index|:noteNumber, |author|:(get author of feedback), |body|:my rangeText(comment text of feedback), |start|:(get start of content of noteScope), |end|:(get end of content of noteScope), |excerpt|:my rangeText(noteScope), |main|:(story type of noteScope is main text story)}
    end tell
end readNote

on getSpan(manuscript, leftPos, rightPos)
    tell application "Microsoft Word"
        if leftPos < 0 or rightPos < leftPos or rightPos > (end of content of text object of manuscript) then error "Invalid range."
        return create range manuscript start leftPos end rightPos
    end tell
end getSpan

on replaceText(manuscript, expectedPath, leftPos, rightPos, oldText, newText)
    if leftPos ≥ rightPos or my sameText(oldText, newText) then error "Expected a nonempty original and a change."
    repeat with separatorChar in {return, linefeed, character id 7, character id 11, character id 12, character id 19, character id 20, character id 21, character id 1}
        if oldText contains (contents of separatorChar) or newText contains (contents of separatorChar) then error "Use plain text within one paragraph."
    end repeat
    tell application "Microsoft Word"
        set targetSpan to my getSpan(manuscript, leftPos, rightPos)
        set paraSpan to text object of paragraph 1 of targetSpan
        set paraStart to start of content of paraSpan
        set paraEnd to end of content of paraSpan
        if rightPos ≥ paraEnd then error "Keep the paragraph mark."
        if (count fields of targetSpan) + (count math objects of targetSpan) + (count inline shapes of targetSpan) + (count hyperlink objects of targetSpan) > 0 then error "Protected content in range."
        repeat with fieldRef in (get fields of paraSpan)
            if leftPos < ((end of content of result range of fieldRef) + 1) and rightPos > ((start of content of field code of fieldRef) - 1) then error "Range overlaps a field."
        end repeat
        set prefixText to my rangeText(my getSpan(manuscript, paraStart, leftPos))
        set suffixText to my rangeText(my getSpan(manuscript, rightPos, paraEnd))
        if not my sameText(content of paraSpan, prefixText & oldText & suffixText) then error "Paragraph mismatch. Refresh the range."
        set fieldsBefore to count fields of paraSpan
        set equationsBefore to count math objects of paraSpan
        set picturesBefore to count inline shapes of paraSpan
        my checkTarget(manuscript, expectedPath)
        if not (track revisions of manuscript) then error "Track changes is off."
        if not my sameText(content of targetSpan, oldText) then error "Original changed."
        set content of targetSpan to newText
        set checkSpan to text object of paragraph 1 of (my getSpan(manuscript, paraStart, paraStart))
        if not my sameText(content of checkSpan, prefixText & newText & suffixText) or (count fields of checkSpan) is not fieldsBefore or (count math objects of checkSpan) is not equationsBefore or (count inline shapes of checkSpan) is not picturesBefore then error "Edited but verification failed. Inspect before retrying or saving."
    end tell
end replaceText

on run arguments
    if application "Microsoft Word" is not running then error "Word is not running."
    set actionName to item 1 of arguments
    tell application "Microsoft Word"
        if (count documents) = 0 then error "No open document."
        set manuscript to active document
        if actionName is "status" then return my asJSON(my documentInfo(manuscript))
        set expectedPath to item 2 of arguments
        if not my sameText(my localPath(manuscript), expectedPath) then error "Wrong document. Check status."
        if actionName is "selection" then
            return my asJSON(my describeRange(text object of selection))
        else if actionName is "paragraph" then
            set paraNumber to item 3 of arguments as integer
            if paraNumber < 1 or paraNumber > (count paragraphs of manuscript) then error "Invalid paragraph."
            return my asJSON(my describeRange(text object of paragraph paraNumber of manuscript))
        else if actionName is "context" then
            set atPos to item 3 of arguments as integer
            set cursorSpan to my getSpan(manuscript, atPos, atPos)
            return my asJSON(my describeRange(text object of paragraph 1 of cursorSpan))
        else if actionName is "range" then
            return my asJSON(my describeRange(my getSpan(manuscript, item 3 of arguments as integer, item 4 of arguments as integer)))
        else if actionName is "comments" then
            set noteCount to count Word comments of manuscript
            set firstNote to 1
            set pageSize to 10
            if (count arguments) ≥ 3 then set firstNote to item 3 of arguments as integer
            if (count arguments) ≥ 4 then
                if item 4 of arguments is "all" then
                    set pageSize to noteCount + 1
                else
                    set pageSize to item 4 of arguments as integer
                end if
            end if
            if firstNote < 1 or pageSize < 1 then error "Invalid page."
            set lastNote to firstNote + pageSize - 1
            if lastNote > noteCount then set lastNote to noteCount
            set noteList to {}
            repeat with noteNumber from firstNote to lastNote
                set end of noteList to my readNote(manuscript, noteNumber as integer)
            end repeat
            if noteCount is not (count Word comments of manuscript) then error "Comment count changed. Refresh comments."
            return my asJSON({|total|:noteCount, |items|:noteList})
        else if actionName is "replace" and (count arguments) = 6 then
            my replaceText(manuscript, expectedPath, item 3 of arguments as integer, item 4 of arguments as integer, item 5 of arguments, item 6 of arguments)
        else if actionName is "delete-comment" and (count arguments) = 7 then
            set noteNumber to item 3 of arguments as integer
            set noteCount to count Word comments of manuscript
            my checkTarget(manuscript, expectedPath)
            set liveNote to my readNote(manuscript, noteNumber)
            if not (|main| of liveNote) or (|start| of liveNote) is not (item 4 of arguments as integer) or not my sameText(|author| of liveNote, item 5 of arguments) or not my sameText(|body| of liveNote, item 6 of arguments) or not my sameText(|excerpt| of liveNote, item 7 of arguments) then error "Comment changed. Refresh comments."
            delete Word comment noteNumber of manuscript
            if (count Word comments of manuscript) is not (noteCount - 1) then error "Check deletion in Word before continuing."
        else if actionName is "save" and (count arguments) = 2 then
            my checkTarget(manuscript, expectedPath)
            save manuscript
            if not (saved of manuscript) then error "Word still reports unsaved changes."
        else
            error "Invalid arguments. See SKILL.md."
        end if
        return my asJSON(my documentInfo(manuscript))
    end tell
end run
