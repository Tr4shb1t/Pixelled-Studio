"""Small drawing instructions only. No imports, eval, jumps or names in programs."""
OPS=("+","-","*","//","%","abs","neg")
COUNT={"dot":5,"line":7,"circle":7,"rect":8,"text":5}

def require(ok):
    if not ok:
        raise ValueError("LED-Programm ungueltig oder zu gross")

def prepare(obj):
    require(set(obj)=={"mode","ms","ops"} and type(obj["ms"]) is int and 16<=obj["ms"]<=2000)
    ops=obj["ops"]
    require(type(ops) is list and 1<=len(ops)<=32)
    tokens=0
    shapes=0
    for cmd in ops:
        require(type(cmd) is list and cmd and type(cmd[0]) is str and cmd[0] in COUNT)
        op=cmd[0]
        if op!="dot":
            shapes+=1
        require(shapes<=6 and len(cmd)==2+COUNT[op])
        if op=="text":
            require(type(cmd[1]) is str and 0<len(cmd[1])<=32)
        else:
            require(cmd[1] is None)
        for exp in cmd[2:]:
            require(type(exp) is list and 1<=len(exp)<=32)
            depth=0
            for tok in exp:
                tokens+=1
                if type(tok) is int:
                    require(-32767<=tok<=32767)
                    depth+=1
                elif tok=="frame":
                    depth+=1
                else:
                    require(type(tok) is str and tok in OPS)
                    if tok not in ("abs","neg"):
                        depth-=1
                require(1<=depth<=12 and tokens<=320)
            require(depth==1)
    return obj["ms"],ops

def value(exp,t):
    if len(exp)==1:
        return t if exp[0]=="frame" else exp[0]
    stack=[]
    for op in exp:
        if type(op) is int:
            stack.append(op)
        elif op=="frame":
            stack.append(t)
        elif op=="abs":
            stack[-1]=abs(stack[-1])
        elif op=="neg":
            stack[-1]=-stack[-1]
        else:
            y=stack.pop()
            x=stack.pop()
            if op=="+":v=x+y
            elif op=="-":v=x-y
            elif op=="*":v=x*y
            elif not y: v=0
            elif op=="//":v=x//y
            else:v=x%y
            stack.append(max(-10000000,min(10000000,v)))
    return stack[0]

def render(m,program,t):
    ms,ops=program
    for cmd in ops:
        name=cmd[0]
        v=[value(e,t) for e in cmd[2:]]
        color=tuple(min(255,max(0,c)) for c in v[-3:])
        x,y=max(-64,min(128,v[0])),max(-64,min(128,v[1]))
        if name=="dot":
            if 0<=x<m.width and 0<=y<m.height:
                m.set_pixel(x,y,color)
        elif name=="line":
            m.set_pixel_line(x,y,max(-64,min(128,v[2])),max(-64,min(128,v[3])),color)
        elif name=="rect":
            m.rect(x,y,max(0,min(64,v[2])),max(0,min(64,v[3])),color,fill=bool(v[4]))
        elif name=="circle":
            m.set_pixel_circle(x,y,min(32,max(0,v[2])),color,fill=bool(v[3]))
        else:
            m.set_text(x,y,cmd[1],color,font="mini")
    return ms
